from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.actions import verified
from apps.accounts.access import has_administrator_permission
from apps.accounts.models import Role
from apps.casework.services import CLOSED, STAFF_ACTIONS, case_roles
from apps.complaints.services import visible_to
from apps.mediation.api import SupplierMediationActions
from .imports import PartnerImports
from .models import Disclosure, Membership, Organisation, Reply, StakeholderRecord


def memberships(user, kind):
    if not user.grants.filter(role=kind).exists():
        return Membership.objects.none()
    return Membership.objects.filter(user=user, organisation__kind=kind)


class RegistryManager(permissions.BasePermission):
    def has_permission(self, request, view):
        return has_administrator_permission(request.user, "registry")


class OrganisationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organisation
        fields = ("id", "name", "kind", "registry_number", "industry", "verified_at")
        read_only_fields = ("verified_at",)


class MembershipInput(serializers.Serializer):
    email = serializers.EmailField(max_length=150)


class Organisations(viewsets.ReadOnlyModelViewSet, mixins.CreateModelMixin):
    queryset = Organisation.objects.all()
    serializer_class = OrganisationSerializer

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return Organisation.objects.none()
        roles = set(user.grants.values_list("role", flat=True))
        if has_administrator_permission(user, "registry") or Role.SUPER_ADMIN in roles:
            return self.queryset
        result = self.queryset.filter(membership__user=user, kind__in=roles)
        if roles & {Role.OFFICER, Role.SUPERVISOR, Role.COMPLIANCE}:
            result = result | self.queryset.filter(kind=Organisation.Type.SUPPLIER)
        return result.distinct()

    def perform_create(self, serializer):
        if not RegistryManager().has_permission(self.request, self):
            raise PermissionDenied()
        serializer.save(verified_by=self.request.user, verified_at=timezone.now())

    @action(detail=True, methods=["post"], permission_classes=[RegistryManager])
    def approve(self, request, pk=None):
        organisation = self.get_object()
        data = MembershipInput(data=request.data)
        data.is_valid(raise_exception=True)
        user = get_object_or_404(get_user_model().objects.filter(is_active=True),
                                 username=data.validated_data["email"].lower())
        if not verified(user) or not user.grants.filter(role=organisation.kind).exists():
            raise ValidationError("The verified account must already hold the matching external role.")
        Membership.objects.get_or_create(user=user, organisation=organisation, defaults={"approved_by": request.user})
        return Response(status=204)


class ReplySerializer(serializers.ModelSerializer):
    body = serializers.CharField(max_length=12000)

    class Meta:
        model = Reply
        fields = ("id", "kind", "body", "created_at")
        read_only_fields = ("created_at",)


class DisclosureSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    summary = serializers.CharField(max_length=12000)

    class Meta:
        model = Disclosure
        fields = ("id", "supplier", "supplier_name", "summary", "deadline", "created_at")
        read_only_fields = ("created_at",)


class SupplierDisclosures(SupplierMediationActions, viewsets.ReadOnlyModelViewSet):
    serializer_class = DisclosureSerializer

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return Disclosure.objects.none()
        return Disclosure.objects.filter(
            supplier__in=memberships(user, Role.SUPPLIER).values("organisation")
        ).select_related("supplier")

    @action(detail=True, methods=["get", "post"])
    def responses(self, request, pk=None):
        disclosure = self.get_object()
        if request.method == "GET":
            records = self.paginate_queryset(disclosure.replies.all())
            return self.get_paginated_response(ReplySerializer(records, many=True).data)
        data = ReplySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            case = get_object_or_404(disclosure.complaint.__class__.objects.select_for_update(), pk=disclosure.complaint_id)
            if case.status in CLOSED:
                raise ValidationError("This disclosure is closed to new responses.")
            data.save(disclosure=disclosure, actor=request.user)
        return Response(data.data, status=201)


class StaffDisclosureActions:
    @action(detail=True, methods=["get", "post"])
    def disclosures(self, request, reference=None):
        complaint = self.get_object()
        roles = case_roles(request.user, complaint)
        if request.method == "GET":
            if not roles & STAFF_ACTIONS.keys():
                raise PermissionDenied()
            page = self.paginate_queryset(complaint.disclosures.select_related("supplier"))
            return self.get_paginated_response(DisclosureSerializer(page, many=True).data)
        data = DisclosureSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                complaint = get_object_or_404(visible_to(request.user).select_for_update(), reference=reference)
                roles = case_roles(request.user, complaint)
                if not roles & {Role.OFFICER, Role.SUPERVISOR} or complaint.status in CLOSED:
                    raise PermissionDenied()
                if data.validated_data["supplier"].kind != Organisation.Type.SUPPLIER:
                    raise ValidationError("Choose a verified supplier.")
                data.save(complaint=complaint, officer=request.user)
        except IntegrityError:
            raise ValidationError("This complaint was already disclosed to this supplier.")
        return Response(data.data, status=201)

    @action(detail=True, methods=["get"], url_path=r"disclosures/(?P<disclosure_id>[0-9]{1,18})/responses")
    def disclosed_responses(self, request, reference=None, disclosure_id=None):
        complaint = self.get_object()
        if not case_roles(request.user, complaint) & STAFF_ACTIONS.keys():
            raise PermissionDenied()
        disclosure = get_object_or_404(complaint.disclosures, pk=disclosure_id)
        page = self.paginate_queryset(disclosure.replies.all())
        return self.get_paginated_response(ReplySerializer(page, many=True).data)


class StakeholderSerializer(serializers.ModelSerializer):
    description = serializers.CharField(max_length=12000)

    class Meta:
        model = StakeholderRecord
        fields = ("id", "organisation", "province", "external_reference", "category", "supplier", "description",
                  "status", "response", "created_at", "reviewed_at")
        read_only_fields = ("status", "response", "created_at", "reviewed_at")


class ReviewInput(serializers.Serializer):
    status = serializers.ChoiceField(choices=(StakeholderRecord.Status.ACCEPTED, StakeholderRecord.Status.REJECTED))
    response = serializers.CharField(max_length=4000)


class StakeholderRecords(PartnerImports, mixins.CreateModelMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = StakeholderSerializer

    def review_provinces(self):
        return self.request.user.grants.filter(role__in=[Role.INTAKE, Role.SUPERVISOR]).values("province")

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return StakeholderRecord.objects.none()
        records = StakeholderRecord.objects.all()
        return records.filter(organisation__in=memberships(user, Role.STAKEHOLDER).values("organisation")) | records.filter(
            province__in=self.review_provinces()
        )

    def perform_create(self, serializer):
        organisation = serializer.validated_data["organisation"]
        if not memberships(self.request.user, Role.STAKEHOLDER).filter(organisation=organisation).exists():
            raise PermissionDenied()
        try:
            with transaction.atomic():
                serializer.save(author=self.request.user)
        except IntegrityError:
            raise ValidationError("This organisation already submitted that reference.")

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        data = ReviewInput(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            record = get_object_or_404(StakeholderRecord.objects.select_for_update(),
                                       province__in=self.review_provinces(), pk=pk)
            if record.status != StakeholderRecord.Status.PENDING:
                raise ValidationError("This record has already been reviewed.")
            for key, value in data.validated_data.items():
                setattr(record, key, value)
            record.reviewer = request.user
            record.reviewed_at = timezone.now()
            record.save(update_fields=["status", "response", "reviewer", "reviewed_at"])
        return Response(self.get_serializer(record).data)
