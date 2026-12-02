import time

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import filters, mixins, permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.access import has_administrator_permission
from apps.accounts.models import ADMINISTRATOR_CAPABILITIES, AdministratorProfile, Grant, Role
from apps.education.api import ContentManager
from .models import AdministrativeEvent, Category, Department, District, RegionalOffice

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
            if user == request.user or user.grants.filter(role=Role.ADMIN).exists():
                raise ValidationError("Administrator accounts require the protected setup process.")
            active = data.validated_data["active"]
            if user.is_active != active:
                user.is_active = active
                # All prior auth sessions fail their hash check, even after reactivation.
                if not active:
                    user.set_unusable_password()
                user.save(update_fields=["password", "is_active"])
                AdministrativeEvent.objects.create(actor=request.user, target=f"user:{user.pk}",
                    action="activate" if active else "suspend", changes={"reason": data.validated_data["reason"]})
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
