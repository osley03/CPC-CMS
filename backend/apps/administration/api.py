from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import filters, mixins, permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts.models import Grant, Province, Role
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

    def get_roles(self, user):
        return [{"role": grant.role, "province": grant.province} for grant in user.grants.all()]

    class Meta:
        model = User
        fields = ("id", "username", "is_active", "roles")


class SuperAdministrator(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.grants.filter(role=Role.SUPER_ADMIN).exists()


class AccountChange(serializers.Serializer):
    active = serializers.BooleanField()
    reason = serializers.CharField(max_length=400)


class AccountAccess(serializers.Serializer):
    role = serializers.ChoiceField(choices=[choice for choice in Role.choices if choice[0] != Role.SUPER_ADMIN])
    province = serializers.ChoiceField(choices=Province.choices, required=False, allow_blank=True)

    PROVINCIAL_ROLES = {
        Role.INTAKE, Role.OFFICER, Role.INVESTIGATOR, Role.MEDIATOR,
        Role.SUPERVISOR, Role.MANAGER, Role.LEGAL, Role.COMPLIANCE,
    }

    def validate(self, attrs):
        if attrs["role"] in self.PROVINCIAL_ROLES and not attrs.get("province"):
            raise serializers.ValidationError({"province": "Choose the province this staff member serves."})
        if attrs["role"] not in self.PROVINCIAL_ROLES:
            attrs["province"] = ""
        return attrs


class ManagedAccounts(viewsets.ReadOnlyModelViewSet):
    queryset = User.objects.all().prefetch_related("grants").order_by("username")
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
            if user == request.user or user.grants.filter(role=Role.SUPER_ADMIN).exists():
                raise ValidationError("Privileged accounts require offline administrative review.")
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
            if user == request.user or user.grants.filter(role=Role.SUPER_ADMIN).exists():
                raise ValidationError("Super Administrator access requires the protected setup process.")
            Grant.objects.filter(user=user).delete()
            Grant.objects.create(user=user, role=data.validated_data["role"], province=data.validated_data["province"])
            AdministrativeEvent.objects.create(
                actor=request.user,
                target=f"user:{user.pk}",
                action="assign_access",
                changes={"role": data.validated_data["role"], "province": data.validated_data["province"]},
            )
        return Response(UserSerializer(user).data)


class Auditor(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.grants.filter(role__in=[Role.AUDITOR, Role.SUPER_ADMIN]).exists()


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
