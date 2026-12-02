from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.accounts.access import has_administrator_permission
from apps.partners.models import Organisation
from .models import Recall, RecallEvent


class RecallSerializer(serializers.ModelSerializer):
    public_notice = serializers.CharField(max_length=12000)
    risk_assessment = serializers.CharField(max_length=12000)

    class Meta:
        model = Recall
        fields = ("id", "product", "manufacturer", "supplier", "province", "batch", "risk_assessment",
                  "public_notice", "status", "published_at", "created_at")
        read_only_fields = ("status", "published_at", "created_at")

    def validate_supplier(self, supplier):
        if supplier.kind != Organisation.Type.SUPPLIER:
            raise ValidationError("Choose a verified supplier.")
        return supplier


class PublicRecallSerializer(serializers.ModelSerializer):
    supplier = serializers.CharField(source="supplier.name")

    class Meta:
        model = Recall
        fields = ("id", "product", "manufacturer", "supplier", "province", "batch",
                  "public_notice", "status", "published_at")


class Alerts(viewsets.ReadOnlyModelViewSet):
    queryset = Recall.objects.filter(published_at__isnull=False).select_related("supplier")
    serializer_class = PublicRecallSerializer
    permission_classes = [permissions.AllowAny]


class Decision(serializers.Serializer):
    operation = serializers.ChoiceField(choices=("approve", "publish", "progress", "close"))
    details = serializers.CharField(max_length=4000)


class Recalls(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = RecallSerializer

    def get_queryset(self):
        if not self.request.user.is_authenticated:
            return Recall.objects.none()
        grants = self.request.user.grants.all()
        if grants.filter(role=Role.EXECUTIVE).exists() or has_administrator_permission(self.request.user, "compliance"):
            return Recall.objects.all()
        scope = grants.filter(role__in=[Role.COMPLIANCE, Role.MANAGER]).values("province")
        return Recall.objects.filter(province__in=scope)

    @transaction.atomic
    def perform_create(self, serializer):
        if not (has_administrator_permission(self.request.user, "compliance") or self.request.user.grants.filter(role=Role.COMPLIANCE,
                                               province=serializer.validated_data["province"]).exists()):
            raise PermissionDenied()
        record = serializer.save(proposer=self.request.user)
        RecallEvent.objects.create(recall=record, actor=self.request.user, operation="propose", details="")

    @action(detail=True, methods=["get", "post"])
    def decisions(self, request, pk=None):
        if request.method == "GET":
            recall = self.get_object()
            page = self.paginate_queryset(recall.events.values("operation", "details", "created_at"))
            return self.get_paginated_response(page)
        data = Decision(data=request.data)
        data.is_valid(raise_exception=True)
        operation = data.validated_data["operation"]
        with transaction.atomic():
            recall = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
            grants = request.user.grants.all()
            if operation == "publish":
                permitted = grants.filter(role=Role.EXECUTIVE).exists() or has_administrator_permission(request.user, "compliance")
            elif operation == "progress":
                permitted = grants.filter(role=Role.COMPLIANCE).exists() or has_administrator_permission(request.user, "compliance")
            else:
                permitted = grants.filter(role=Role.MANAGER).exists() or has_administrator_permission(request.user, "compliance")
            if not permitted or (operation in {"approve", "publish"} and recall.proposer_id == request.user.pk):
                raise PermissionDenied()
            prior, target = {
                "approve": (Recall.Status.PROPOSED, Recall.Status.APPROVED),
                "publish": (Recall.Status.APPROVED, Recall.Status.PUBLISHED),
                "progress": (Recall.Status.PUBLISHED, Recall.Status.PUBLISHED),
                "close": (Recall.Status.PUBLISHED, Recall.Status.CLOSED),
            }[operation]
            if recall.status != prior:
                raise ValidationError("This action is unavailable at the current status.")
            recall.status = target
            if operation == "publish":
                recall.published_at = timezone.now()
            recall.save(update_fields=["status", "published_at"])
            RecallEvent.objects.create(recall=recall, actor=request.user, **data.validated_data)
        return Response(self.get_serializer(recall).data)
