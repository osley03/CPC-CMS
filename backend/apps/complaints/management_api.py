from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import Grant, Province, Role
from apps.casework.models import Entry, Remedy
from apps.notifications.services import record_workflow
from .models import CaseControlEvent, SpecialistAssignment, Status, WorkflowEvent
from .services import visible_to

SPECIALISTS = (Role.INVESTIGATOR, Role.MEDIATOR, Role.LEGAL)


class ControlInput(serializers.Serializer):
    operation = serializers.ChoiceField(choices=CaseControlEvent.Operation.choices)
    officer = serializers.IntegerField(min_value=1, required=False)
    role = serializers.ChoiceField(choices=SPECIALISTS, required=False)
    province = serializers.ChoiceField(choices=Province.choices, required=False)
    reason = serializers.CharField(max_length=4000)


class ManagementActions:
    @action(detail=True, methods=["get", "post"], url_path="case-control")
    def case_control(self, request, reference=None):
        if request.method == "GET":
            complaint = self.get_object()
            scoped = request.user.grants.filter(province=complaint.province)
            administrator = request.user.grants.filter(role=Role.ADMIN).exists()
            supervisor = administrator or scoped.filter(role=Role.SUPERVISOR).exists()
            manager = scoped.filter(role=Role.MANAGER).exists()
            if not administrator and not supervisor and not manager:
                raise PermissionDenied()
            controls = complaint.control_events.values("operation", "reason", "changes", "created_at")
            candidates = Grant.objects.filter(
                role=Role.ADMIN, user__is_active=True,
            ).order_by("role", "user__username").values("role", "user_id", "user__username")
            targets = ([province for province, _ in Province.choices if province != complaint.province]
                       if administrator else request.user.grants.filter(role=Role.MANAGER).exclude(
                province=complaint.province,
            ).values_list("province", flat=True).distinct())
            page = self.paginate_queryset(controls)
            result = self.get_paginated_response(page)
            result.data.update(candidates=list(candidates), targets=list(targets), supervisor=supervisor)
            return result
        data = ControlInput(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            complaint = get_object_or_404(visible_to(request.user).select_for_update(), reference=reference)
            values = data.validated_data
            operation = values["operation"]
            role = Role.MANAGER if operation == CaseControlEvent.Operation.TRANSFER else Role.SUPERVISOR
            if not (request.user.grants.filter(role=Role.ADMIN).exists() or request.user.grants.filter(role=role, province=complaint.province).exists()):
                raise PermissionDenied()
            if operation == CaseControlEvent.Operation.REOPEN:
                changes = self.reopen(complaint, request.user, values["reason"])
            else:
                if complaint.status in {Status.CLOSED, Status.REJECTED}:
                    raise ValidationError("An active case is required.")
                changes = (self.transfer(complaint, request.user, values.get("province"))
                           if operation == CaseControlEvent.Operation.TRANSFER
                           else self.assign(complaint, values))
            CaseControlEvent.objects.create(complaint=complaint, actor=request.user, operation=operation,
                                            reason=values["reason"], changes=changes)
        return Response(status=201)

    @staticmethod
    def reopen(complaint, actor, reason):
        if complaint.status not in {Status.CLOSED, Status.REJECTED}:
            raise ValidationError("Only closed or rejected complaints can be reopened.")
        if not complaint.casework.filter(kind__in=[Entry.Kind.REVIEW, Entry.Kind.REOPEN],
                                         created_at__gt=complaint.updated_at).exists():
            raise ValidationError("A consumer request after the most recent decision is required.")
        complaint.remedies.exclude(state=Remedy.State.ARCHIVED).update(state=Remedy.State.ARCHIVED)
        previous = complaint.status
        complaint.status = Status.INVESTIGATING if complaint.officer_id else Status.ACCEPTED
        complaint.save(update_fields=["status", "updated_at"])
        event = WorkflowEvent.objects.create(complaint=complaint, actor=actor, before=previous,
                                             after=complaint.status, note=reason,
                                             officer=complaint.officer, public_summary="The complaint was reopened for review.")
        record_workflow(event)
        return {"before": previous, "after": complaint.status}

    @staticmethod
    def transfer(complaint, actor, destination):
        if not destination or destination == complaint.province or not (actor.grants.filter(role=Role.ADMIN).exists() or actor.grants.filter(
            role=Role.MANAGER, province=destination,
        ).exists()):
            raise ValidationError("The destination must be another province in your authorised scope.")
        if complaint.status not in {Status.SUBMITTED, Status.ACCEPTED, Status.ASSIGNED, Status.INVESTIGATING}:
            raise ValidationError("Transfer is only available before a remedy proposal.")
        previous = complaint.province
        previous_status = complaint.status
        previous_officer = complaint.officer_id
        complaint.province = destination
        complaint.officer = None
        if previous_status in {Status.ASSIGNED, Status.INVESTIGATING}:
            complaint.status = Status.ACCEPTED
        complaint.save(update_fields=["province", "officer", "status", "updated_at"])
        SpecialistAssignment.objects.filter(complaint=complaint).delete()
        if previous_status != complaint.status:
            event = WorkflowEvent.objects.create(complaint=complaint, actor=actor, before=previous_status,
                                                 after=complaint.status, public_summary="The complaint was transferred.")
            record_workflow(event)
        return {"from_province": previous, "to_province": destination, "previous_officer": previous_officer}

    @staticmethod
    def assign(complaint, values):
        operation = values["operation"]
        role = values.get("role") if operation == CaseControlEvent.Operation.SPECIALIST else Role.OFFICER
        if role is None:
            raise ValidationError("Choose a specialist role.")
        person = get_user_model().objects.filter(
            pk=values.get("officer"), is_active=True, grants__role=Role.ADMIN,
        ).first()
        if person is None:
            raise ValidationError("Choose an active Administrator.")
        if role != Role.OFFICER:
            prior = SpecialistAssignment.objects.filter(complaint=complaint, role=role).first()
            SpecialistAssignment.objects.update_or_create(complaint=complaint, role=role, defaults={"user": person})
            return {"role": role, "previous_officer": prior.user_id if prior else None, "assigned_to": person.pk}
        if complaint.officer_id is None or complaint.officer_id == person.pk:
            raise ValidationError("Choose a different officer for an already assigned case.")
        prior = complaint.officer_id
        complaint.officer = person
        complaint.save(update_fields=["officer", "updated_at"])
        return {"role": role, "previous_officer": prior, "assigned_to": person.pk}
