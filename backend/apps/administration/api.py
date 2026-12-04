import time

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import filters, mixins, permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.access import has_administrator_permission
from apps.accounts.models import ADMINISTRATOR_CAPABILITIES, AdministratorProfile, Grant, Role
from apps.education.api import ContentManager
from apps.casework.models import Survey
from .models import AdministrativeEvent, Category, Committee, CommitteeAssignment, CommitteeMeeting, CommitteeMember, Department, District, RegionalOffice

User = get_user_model()


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "guidance", "department", "priority", "suggested_days", "active")


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ("id", "name", "active")


class DistrictSerializer(serializers.ModelSerializer):
    class Meta:
        model = District
        fields = ("id", "name", "province", "active")


class OfficeSerializer(serializers.ModelSerializer):
    class Meta:
        model = RegionalOffice
        fields = ("id", "name", "district", "address", "active")


class Catalogue(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.filter(active=True)
    permission_classes = [permissions.AllowAny]
    serializer_class = CategorySerializer
    pagination_class = None


class SettingsStore(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    permission_classes = [ContentManager]
    http_method_names = ["get", "post", "patch", "head", "options"]

    @transaction.atomic
    def perform_create(self, serializer):
        record = serializer.save()
        self.log_change(record, "create")

    @transaction.atomic
    def perform_update(self, serializer):
        record = self.get_queryset().select_for_update().get(pk=serializer.instance.pk)
        serializer.instance = record
        serializer.save()
        self.log_change(record, "update")

    def log_change(self, record, operation):
        AdministrativeEvent.objects.create(actor=self.request.user, action=operation,
                                           target=f"{record._meta.label_lower}:{record.pk}",
                                           changes={"name": record.name, "active": record.active})


class Categories(SettingsStore):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer


class Departments(SettingsStore):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer


class Districts(SettingsStore):
    queryset = District.objects.all()
    serializer_class = DistrictSerializer


class Offices(SettingsStore):
    queryset = RegionalOffice.objects.all()
    serializer_class = OfficeSerializer


class UserSerializer(serializers.ModelSerializer):
    roles = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()

    def get_roles(self, user):
        return [{"role": grant.role, "province": grant.province} for grant in user.grants.all()]

    def get_permissions(self, user):
        if not user.grants.filter(role=Role.ADMIN).exists():
            return []
        try:
            return user.administrator_profile.permissions
        except AdministratorProfile.DoesNotExist:
            return list(ADMINISTRATOR_CAPABILITIES)

    class Meta:
        model = User
        fields = ("id", "username", "is_active", "roles", "permissions")


class SuperAdministrator(permissions.BasePermission):
    def has_permission(self, request, view):
        return has_administrator_permission(request.user, "configuration")


class AccountChange(serializers.Serializer):
    active = serializers.BooleanField()
    reason = serializers.CharField(max_length=400)


class AccountAccess(serializers.Serializer):
    # Administrator credentials must only be created through the protected
    # setup endpoint, where a TOTP factor is enrolled atomically with the
    # account.  Ordinary account editing must never create an MFA-less admin.
    role = serializers.ChoiceField(choices=[(Role.CONSUMER, "Consumer")])


class AdministratorPermissions(serializers.Serializer):
    permissions = serializers.ListField(child=serializers.ChoiceField(choices=ADMINISTRATOR_CAPABILITIES), allow_empty=True)


class ManagedAccounts(viewsets.ReadOnlyModelViewSet):
    queryset = User.objects.all().prefetch_related("grants").select_related("administrator_profile").order_by("username")
    serializer_class = UserSerializer
    permission_classes = [SuperAdministrator]
    filter_backends = [filters.SearchFilter]
    search_fields = ("username",)

    @action(detail=True, methods=["post"])
    def activation(self, request, pk=None):
        data = AccountChange(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            user = get_object_or_404(User.objects.select_for_update(), pk=self.get_object().pk)
            if user == request.user:
                raise ValidationError("You cannot suspend or reactivate your own account.")
            active = data.validated_data["active"]
            if not active and user.grants.filter(role=Role.ADMIN).exists():
                remaining_configuration_administrators = [candidate for candidate in User.objects.filter(
                    is_active=True, grants__role=Role.ADMIN,
                ).exclude(pk=user.pk).distinct() if has_administrator_permission(candidate, "configuration")]
                if not remaining_configuration_administrators:
                    raise ValidationError("Keep at least one active Administrator with system configuration access.")
            if user.is_active != active:
                user.is_active = active
                # All prior auth sessions fail their hash check, even after reactivation.
                if not active:
                    user.set_unusable_password()
                user.save(update_fields=["password", "is_active"])
                AdministrativeEvent.objects.create(actor=request.user, target=f"user:{user.pk}",
                    action="activate" if active else "suspend", changes={"reason": data.validated_data["reason"], "administrator": user.grants.filter(role=Role.ADMIN).exists()})
        return Response(UserSerializer(user).data)

    @action(detail=True, methods=["post"])
    def access(self, request, pk=None):
        data = AccountAccess(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            user = get_object_or_404(User.objects.select_for_update(), pk=self.get_object().pk)
            if user == request.user or user.grants.filter(role=Role.ADMIN).exists():
                raise ValidationError("Administrator access requires the protected setup process.")
            Grant.objects.filter(user=user).delete()
            Grant.objects.create(user=user, role=data.validated_data["role"])
            AdministrativeEvent.objects.create(
                actor=request.user,
                target=f"user:{user.pk}",
                action="assign_access",
                changes={"role": data.validated_data["role"]},
            )
        return Response(UserSerializer(user).data)

    @action(detail=True, methods=["post"])
    def permissions(self, request, pk=None):
        data = AdministratorPermissions(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            user = get_object_or_404(User.objects.select_for_update(), pk=self.get_object().pk)
            if user == request.user or not user.grants.filter(role=Role.ADMIN).exists():
                raise ValidationError("Only another Administrator account can receive a permission profile.")
            profile, _ = AdministratorProfile.objects.update_or_create(
                user=user, defaults={"permissions": data.validated_data["permissions"]},
            )
            AdministrativeEvent.objects.create(actor=request.user, target=f"administrator:{user.pk}", action="set_permissions",
                                               changes={"permissions": profile.permissions})
        return Response(UserSerializer(user).data)


class Auditor(permissions.BasePermission):
    def has_permission(self, request, view):
        return has_administrator_permission(request.user, "audit")


class AuditSerializer(serializers.ModelSerializer):
    actor = serializers.CharField(source="actor.username")

    class Meta:
        model = AdministrativeEvent
        fields = ("id", "actor", "action", "target", "changes", "created_at")


class AuditEvents(viewsets.ReadOnlyModelViewSet):
    queryset = AdministrativeEvent.objects.select_related("actor")
    serializer_class = AuditSerializer
    permission_classes = [Auditor]
    filter_backends = [filters.SearchFilter]
    search_fields = ("action", "target")


class SystemHealth(APIView):
    """Expose operational readiness without exposing secrets or credentials."""

    permission_classes = [SuperAdministrator]

    def get(self, request):
        started = time.monotonic()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            database = {"status": "healthy", "latency_ms": round((time.monotonic() - started) * 1000, 1)}
        except Exception:
            database = {"status": "unavailable", "latency_ms": None}
        return Response({
            "database": database,
            "security": {
                "debug": settings.DEBUG,
                "https_redirect": settings.SECURE_SSL_REDIRECT,
                "totp_configured": bool(settings.ICPCMS_TOTP_KEY),
                "trusted_gateway": settings.ICPCMS_TRUST_GATEWAY,
            },
            "delivery": {"smtp_configured": bool(settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD)},
            "evidence_storage": settings.STORAGES["evidence"]["BACKEND"].rsplit(".", 1)[-1],
        })


class RegistryPermission(permissions.BasePermission):
    def has_permission(self, request, view):
        return has_administrator_permission(request.user, "registry")


class ConsumerRegistrySerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    telephone = serializers.SerializerMethodField()
    province = serializers.SerializerMethodField()
    district = serializers.SerializerMethodField()
    complaint_count = serializers.IntegerField(read_only=True)
    active_complaint_count = serializers.IntegerField(read_only=True)
    resolved_complaint_count = serializers.IntegerField(read_only=True)
    recent_complaints = serializers.SerializerMethodField()

    def profile(self, user):
        try:
            return user.consumer_profile
        except Exception:
            return None

    def get_full_name(self, user):
        profile = self.profile(user)
        return profile.full_name if profile and profile.full_name else user.username

    def get_telephone(self, user):
        profile = self.profile(user)
        return profile.telephone if profile else ""

    def get_province(self, user):
        profile = self.profile(user)
        return profile.province if profile else ""

    def get_district(self, user):
        profile = self.profile(user)
        return profile.district if profile else ""

    def get_recent_complaints(self, user):
        return list(user.complaints.order_by("-updated_at").values(
            "reference", "subject", "supplier", "status", "created_at", "updated_at", "due_at",
        )[:25])

    class Meta:
        model = User
        fields = ("id", "username", "email", "full_name", "telephone", "province", "district", "date_joined",
                  "complaint_count", "active_complaint_count", "resolved_complaint_count", "recent_complaints")


class ConsumerRegistry(viewsets.ReadOnlyModelViewSet):
    """Permission-scoped consumer directory, backed by real account and complaint records."""
    serializer_class = ConsumerRegistrySerializer
    permission_classes = [RegistryPermission]
    filter_backends = [filters.SearchFilter]
    search_fields = ("username", "email", "consumer_profile__full_name", "consumer_profile__telephone")

    def get_queryset(self):
        from apps.complaints.models import Status
        active_statuses = [Status.SUBMITTED, Status.ACCEPTED, Status.ASSIGNED, Status.INVESTIGATING, Status.PROPOSED, Status.APPROVED]
        return User.objects.filter(is_active=True, grants__role=Role.CONSUMER).distinct().select_related("consumer_profile").annotate(
            complaint_count=Count("complaints", distinct=True),
            active_complaint_count=Count("complaints", filter=Q(complaints__status__in=active_statuses), distinct=True),
            resolved_complaint_count=Count("complaints", filter=Q(complaints__status=Status.VERIFIED), distinct=True),
        ).order_by("username")


class FeedbackPermission(permissions.BasePermission):
    def has_permission(self, request, view):
        return has_administrator_permission(request.user, "reporting")


class ConsumerFeedbackSerializer(serializers.ModelSerializer):
    reference = serializers.UUIDField(source="complaint.reference", read_only=True)
    complaint_subject = serializers.CharField(source="complaint.subject", read_only=True)
    consumer = serializers.CharField(source="consumer.username", read_only=True)

    class Meta:
        model = Survey
        fields = ("id", "reference", "complaint_subject", "consumer", "overall", "communication", "resolution", "comments", "created_at")


class ConsumerFeedback(viewsets.ReadOnlyModelViewSet):
    serializer_class = ConsumerFeedbackSerializer
    permission_classes = [FeedbackPermission]
    filter_backends = [filters.SearchFilter]
    search_fields = ("complaint__reference", "complaint__subject", "consumer__username", "comments")

    def get_queryset(self):
        return Survey.objects.select_related("complaint", "consumer").order_by("-created_at", "-pk")

    @action(detail=False, methods=["get"])
    def summary(self, request):
        from django.db.models import Avg
        aggregates = self.get_queryset().aggregate(overall=Avg("overall"), communication=Avg("communication"), resolution=Avg("resolution"))
        return Response({"responses": self.get_queryset().count(), **{name: round(value, 2) if value is not None else None for name, value in aggregates.items()}})


class CommitteePermission(permissions.BasePermission):
    def has_permission(self, request, view):
        return has_administrator_permission(request.user, "complaint_operations")


class CommitteeSerializer(serializers.ModelSerializer):
    member_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Committee
        fields = ("id", "name", "mandate", "province", "active", "created_at", "member_count")
        read_only_fields = ("created_at", "member_count")


class CommitteeInput(serializers.Serializer):
    email = serializers.EmailField(max_length=150)


class AssignmentInput(serializers.Serializer):
    reference = serializers.UUIDField()
    reason = serializers.CharField(max_length=4000, required=False, allow_blank=True)


class MeetingInput(serializers.Serializer):
    scheduled_for = serializers.DateTimeField()
    agenda = serializers.CharField(max_length=12000)
    minutes = serializers.CharField(max_length=30000, required=False, allow_blank=True)


class Committees(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    queryset = Committee.objects.all()
    serializer_class = CommitteeSerializer
    permission_classes = [CommitteePermission]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        return self.queryset.annotate(member_count=Count("members"))

    def perform_create(self, serializer):
        committee = serializer.save()
        AdministrativeEvent.objects.create(actor=self.request.user, action="create_committee", target=f"committee:{committee.pk}", changes={"name": committee.name})

    def perform_update(self, serializer):
        committee = serializer.save()
        AdministrativeEvent.objects.create(actor=self.request.user, action="update_committee", target=f"committee:{committee.pk}", changes={"name": committee.name})

    @action(detail=True, methods=["get", "post"])
    def members(self, request, pk=None):
        committee = self.get_object()
        if request.method == "GET":
            return Response({"results": list(committee.members.select_related("user").values("id", "user__username", "added_at"))})
        data = CommitteeInput(data=request.data)
        data.is_valid(raise_exception=True)
        user = get_object_or_404(User.objects.filter(username=data.validated_data["email"].lower(), is_active=True, grants__role=Role.ADMIN))
        CommitteeMember.objects.get_or_create(committee=committee, user=user)
        AdministrativeEvent.objects.create(actor=request.user, action="add_committee_member", target=f"committee:{committee.pk}", changes={"user": user.username})
        return Response(status=204)

    @action(detail=True, methods=["get", "post"])
    def assignments(self, request, pk=None):
        committee = self.get_object()
        if request.method == "GET":
            return Response({"results": list(committee.assignments.select_related("complaint").values("id", "complaint__reference", "complaint__subject", "reason", "created_at"))})
        data = AssignmentInput(data=request.data)
        data.is_valid(raise_exception=True)
        from apps.complaints.models import Complaint
        complaint = get_object_or_404(Complaint, reference=data.validated_data["reference"])
        assignment = CommitteeAssignment.objects.create(committee=committee, complaint=complaint, assigned_by=request.user, reason=data.validated_data["reason"])
        AdministrativeEvent.objects.create(actor=request.user, action="assign_committee", target=f"complaint:{complaint.reference}", changes={"committee": committee.name, "assignment": assignment.pk})
        return Response({"id": assignment.pk}, status=201)

    @action(detail=True, methods=["get", "post"])
    def meetings(self, request, pk=None):
        committee = self.get_object()
        if request.method == "GET":
            return Response({"results": list(committee.meetings.values("id", "scheduled_for", "agenda", "minutes", "created_at"))})
        data = MeetingInput(data=request.data)
        data.is_valid(raise_exception=True)
        meeting = CommitteeMeeting.objects.create(committee=committee, created_by=request.user, **data.validated_data)
        AdministrativeEvent.objects.create(actor=request.user, action="schedule_committee_meeting", target=f"committee:{committee.pk}", changes={"meeting": meeting.pk})
        return Response({"id": meeting.pk}, status=201)
