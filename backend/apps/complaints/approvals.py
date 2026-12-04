from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.access import has_administrator_permission
from .models import ApprovalRequest


class ApprovalInput(serializers.Serializer):
    kind = serializers.ChoiceField(choices=ApprovalRequest.Kind.choices)
    reason = serializers.CharField(max_length=4000)


class DecisionInput(serializers.Serializer):
    state = serializers.ChoiceField(choices=[ApprovalRequest.State.APPROVED, ApprovalRequest.State.REJECTED])
    reason = serializers.CharField(max_length=4000)


class ApprovalActions:
    @action(detail=True, methods=["get", "post"], url_path="approvals")
    def approvals(self, request, reference=None):
        if not has_administrator_permission(request.user, "complaint_operations"):
            raise PermissionDenied()
        complaint = self.get_object()
        if request.method == "GET":
            return Response({"results": list(complaint.approval_requests.values("id", "kind", "reason", "state", "requested_by__username", "decided_by__username", "decision_reason", "created_at", "decided_at"))})
        data = ApprovalInput(data=request.data); data.is_valid(raise_exception=True)
        request_item = ApprovalRequest.objects.create(complaint=complaint, requested_by=request.user, **data.validated_data)
        return Response({"id": request_item.pk}, status=201)

    @action(detail=True, methods=["post"], url_path=r"approvals/(?P<approval_id>[0-9]+)/decision")
    def approval_decision(self, request, reference=None, approval_id=None):
        if not has_administrator_permission(request.user, "complaint_operations"):
            raise PermissionDenied()
        data = DecisionInput(data=request.data); data.is_valid(raise_exception=True)
        with transaction.atomic():
            item = get_object_or_404(self.get_object().approval_requests.select_for_update(), pk=approval_id, state=ApprovalRequest.State.PENDING)
            if item.requested_by_id == request.user.pk:
                raise ValidationError("An administrator cannot approve their own request.")
            item.state = data.validated_data["state"]; item.decision_reason = data.validated_data["reason"]; item.decided_by = request.user; item.decided_at = timezone.now(); item.save()
        return Response(status=204)
