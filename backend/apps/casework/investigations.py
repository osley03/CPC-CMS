from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.complaints.services import visible_to
from .models import Investigation, InvestigationEvent
from .services import CLOSED, case_roles


INVESTIGATION_ROLES = {Role.OFFICER, Role.INVESTIGATOR, Role.SUPERVISOR}


class InvestigationInput(serializers.Serializer):
    operation = serializers.ChoiceField(choices=InvestigationEvent.Operation.choices)
    text = serializers.CharField(max_length=12000)


class InvestigationActions:
    @action(detail=True, methods=["get", "post"])
    def investigation(self, request, reference=None):
        complaint = self.get_object()
        roles = case_roles(request.user, complaint)
        if not roles & INVESTIGATION_ROLES:
            raise PermissionDenied()
        if request.method == "GET":
            record = Investigation.objects.filter(complaint=complaint).first()
            return Response({
                "state": record.state if record else None,
                "plan": record.plan if record else "",
                "findings": record.findings if record else "",
                "actions": operations(complaint, record, roles),
                "events": list(record.events.values("id", "operation", "text", "created_at")[:100]) if record else [],
            })
        data = InvestigationInput(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            complaint = get_object_or_404(visible_to(request.user).select_for_update(), reference=reference)
            roles = case_roles(request.user, complaint)
            record = Investigation.objects.filter(complaint=complaint).first()
            operation = data.validated_data["operation"]
            text = data.validated_data["text"]
            if operation not in operations(complaint, record, roles):
                raise PermissionDenied("That investigation action is unavailable.")
            if not record:
                record = Investigation.objects.create(complaint=complaint, plan=text)
            elif operation == InvestigationEvent.Operation.SUBMIT:
                record.findings = text
                record.state = Investigation.State.SUBMITTED
                record.save(update_fields=["findings", "state"])
            elif operation in {InvestigationEvent.Operation.APPROVE, InvestigationEvent.Operation.RETURN}:
                last_submission = record.events.filter(operation=InvestigationEvent.Operation.SUBMIT).first()
                if last_submission and last_submission.actor_id == request.user.pk:
                    raise PermissionDenied("A different supervisor must review the findings.")
                record.state = (Investigation.State.APPROVED if operation == InvestigationEvent.Operation.APPROVE
                                else Investigation.State.DRAFT)
                record.save(update_fields=["state"])
            InvestigationEvent.objects.create(investigation=record, actor=request.user, operation=operation, text=text)
        return Response({"state": record.state}, status=201)


def operations(complaint, record, roles):
    operation = InvestigationEvent.Operation
    if complaint.status in CLOSED:
        return []
    can_write = bool(roles & {Role.OFFICER, Role.INVESTIGATOR})
    if record is None:
        return [operation.PLAN] if can_write else []
    if record.state == Investigation.State.DRAFT and can_write:
        return [operation.INSPECTION, operation.INTERVIEW, operation.SUBMIT]
    if record.state == Investigation.State.SUBMITTED and Role.SUPERVISOR in roles:
        return [operation.APPROVE, operation.RETURN]
    return []
