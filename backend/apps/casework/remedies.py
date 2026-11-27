from decimal import Decimal

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.complaints.models import Status
from apps.complaints.services import visible_to
from .models import Remedy, RemedyCheck
from .services import STAFF_ACTIONS, case_roles


class RemedySerializer(serializers.ModelSerializer):
    description = serializers.CharField(max_length=4000)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0.01"), allow_null=True, required=False)

    class Meta:
        model = Remedy
        fields = ("id", "kind", "description", "amount", "currency", "deadline", "state", "verified_at")
        read_only_fields = ("state", "verified_at")

    def validate(self, values):
        if (values.get("amount") is not None) != bool(values.get("currency")):
            raise ValidationError("A financial amount requires a currency, and vice versa.")
        if values["kind"] in {Remedy.Kind.REFUND, Remedy.Kind.COMPENSATION} and values.get("amount") is None:
            raise ValidationError("Record the promised financial amount and currency.")
        return values


class AssessmentInput(serializers.Serializer):
    finding = serializers.ChoiceField(choices=RemedyCheck.Finding.choices)
    note = serializers.CharField(max_length=4000)


class RemedyActions:
    @action(detail=True, methods=["get", "post"])
    def remedies(self, request, reference=None):
        if request.method == "GET":
            complaint = self.get_object()
            roles = case_roles(request.user, complaint)
            items = complaint.remedies.all()
            if not roles & STAFF_ACTIONS.keys():
                items = items.exclude(state=Remedy.State.PROPOSED)
            rows = self.paginate_queryset(items)
            result = self.get_paginated_response(RemedySerializer(rows, many=True).data)
            result.data.update(
                can_propose=Role.OFFICER in roles and complaint.status == Status.INVESTIGATING,
                can_assess=Role.COMPLIANCE in roles and complaint.status == Status.APPROVED,
            )
            return result
        data = RemedySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            complaint = get_object_or_404(visible_to(request.user).select_for_update(), reference=reference)
            if Role.OFFICER not in case_roles(request.user, complaint) or complaint.status != Status.INVESTIGATING:
                raise PermissionDenied()
            data.save(complaint=complaint, proposed_by=request.user)
        return Response(data.data, status=201)

    @action(detail=True, methods=["post"], url_path=r"remedies/(?P<remedy_id>[0-9]{1,18})/assess")
    def assess_remedy(self, request, reference=None, remedy_id=None):
        data = AssessmentInput(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            complaint = get_object_or_404(visible_to(request.user).select_for_update(), reference=reference)
            if Role.COMPLIANCE not in case_roles(request.user, complaint) or complaint.status != Status.APPROVED:
                raise PermissionDenied()
            remedy = get_object_or_404(complaint.remedies, pk=remedy_id)
            if remedy.state not in {Remedy.State.AGREED, Remedy.State.PARTIAL, Remedy.State.NONCOMPLIANT}:
                raise ValidationError("Only outstanding agreed obligations can be assessed.")
            check = RemedyCheck.objects.create(remedy=remedy, officer=request.user, **data.validated_data)
            remedy.state = check.finding
            remedy.verified_at = timezone.now() if remedy.state == Remedy.State.VERIFIED else None
            remedy.save(update_fields=["state", "verified_at"])
        return Response(RemedySerializer(remedy).data)
