from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.casework.services import CLOSED, case_roles
from apps.complaints.services import visible_to
from .models import Mediation, MediationEvent, Proposal, Session


class MediationInput(serializers.Serializer):
    disclosure = serializers.IntegerField(min_value=1)


class SessionInput(serializers.Serializer):
    scheduled_for = serializers.DateTimeField()
    venue = serializers.CharField(max_length=220)


class AttendanceInput(serializers.Serializer):
    session = serializers.IntegerField(min_value=1)
    consumer_attended = serializers.BooleanField()
    supplier_attended = serializers.BooleanField()
    internal_notes = serializers.CharField(max_length=12000)


class ProposalInput(serializers.Serializer):
    terms = serializers.CharField(max_length=12000)


class VoteInput(serializers.Serializer):
    proposal = serializers.IntegerField(min_value=1)
    decision = serializers.ChoiceField(choices=Proposal.Decision.choices)


class OutcomeInput(serializers.Serializer):
    note = serializers.CharField(max_length=4000)


def view(mediation, party, *, staff=False, can_start=False):
    if mediation is None:
        return {"case": None, "party": party, "can_start": can_start}
    fields = ["id", "scheduled_for", "venue", "recorded_at"]
    if staff:
        fields.extend(["consumer_attended", "supplier_attended", "internal_notes"])
    return {
        "case": {"result": mediation.result, "sessions": list(mediation.sessions.values(*fields)[:100]),
                 "proposals": list(mediation.proposals.values(
                     "id", "reference", "terms", "consumer_decision", "supplier_decision", "created_at",
                 )[:100])},
        "party": party,
        "can_start": False,
    }


def execute(mediation, user, party, operation, request_data):
    if mediation.result != Mediation.Result.OPEN or mediation.complaint.status in CLOSED:
        raise ValidationError("This mediation is closed.")
    if operation == "decision":
        return vote(mediation, user, party, request_data)
    if party != "mediator":
        raise PermissionDenied()
    serializer = {
        "session": SessionInput, "attendance": AttendanceInput, "proposal": ProposalInput, "unsuccessful": OutcomeInput,
    }.get(operation)
    if serializer is None:
        raise ValidationError("Unknown mediation action.")
    data = serializer(data=request_data)
    data.is_valid(raise_exception=True)
    values = data.validated_data
    details = {}
    if operation == "session":
        if values["scheduled_for"] <= timezone.now():
            raise ValidationError("Choose a future session time.")
        row = Session.objects.create(mediation=mediation, **values)
        details["session"] = row.pk
    elif operation == "attendance":
        row = get_object_or_404(mediation.sessions, pk=values.pop("session"))
        if row.recorded_at or row.scheduled_for > timezone.now():
            raise ValidationError("Attendance can be recorded once the session begins.")
        for field, value in values.items():
            setattr(row, field, value)
        row.recorded_at = timezone.now()
        row.save(update_fields=[*values, "recorded_at"])
        details["session"] = row.pk
    elif operation == "proposal":
        current = mediation.proposals.first()
        if current and Proposal.Decision.REJECT not in {current.consumer_decision, current.supplier_decision}:
            raise ValidationError("The current proposal still awaits a decision.")
        row = Proposal.objects.create(mediation=mediation, author=user, **values)
        details["proposal"] = row.pk
    else:
        mediation.result = Mediation.Result.UNSUCCESSFUL
        mediation.outcome_note = values["note"]
        mediation.save(update_fields=["result", "outcome_note"])
    MediationEvent.objects.create(mediation=mediation, actor=user, action=operation, details=details)


def vote(mediation, user, party, request_data):
    if party not in {"consumer", "supplier"}:
        raise PermissionDenied()
    data = VoteInput(data=request_data)
    data.is_valid(raise_exception=True)
    proposal = get_object_or_404(mediation.proposals, pk=data.validated_data["proposal"])
    if proposal != mediation.proposals.first() or Proposal.Decision.REJECT in {proposal.consumer_decision, proposal.supplier_decision}:
        raise ValidationError("Select the current open proposal.")
    field = f"{party}_decision"
    if getattr(proposal, field):
        raise ValidationError("Your party has already responded.")
    decision = data.validated_data["decision"]
    setattr(proposal, field, decision)
    proposal.save(update_fields=[field])
    if proposal.consumer_decision == proposal.supplier_decision == Proposal.Decision.ACCEPT:
        mediation.result = Mediation.Result.AGREED
        mediation.save(update_fields=["result"])
    MediationEvent.objects.create(mediation=mediation, actor=user, action="decision",
                                 details={"proposal": proposal.pk, "party": party, "decision": decision})


def case_party(user, complaint):
    roles = case_roles(user, complaint)
    if Role.MEDIATOR in roles:
        return "mediator"
    if Role.CONSUMER in roles:
        return "consumer"
    if Role.SUPERVISOR in roles:
        return "supervisor"
    raise PermissionDenied()


class MediationActions:
    @action(detail=True, methods=["get", "post"])
    def mediation(self, request, reference=None):
        if request.method == "GET":
            complaint = self.get_object()
            party = case_party(request.user, complaint)
            record = Mediation.objects.filter(complaint=complaint).first()
            body = view(record, party, staff=party in {"mediator", "supervisor"},
                        can_start=party == "mediator" and complaint.status not in CLOSED)
            if body["can_start"]:
                body["disclosures"] = list(complaint.disclosures.values("id", "supplier__name")[:100])
            return Response(body)
        with transaction.atomic():
            complaint = get_object_or_404(visible_to(request.user).select_for_update(), reference=reference)
            party = case_party(request.user, complaint)
            operation = serializers.ChoiceField(choices=(
                "start", "session", "attendance", "proposal", "decision", "unsuccessful",
            )).run_validation(request.data.get("operation"))
            record = Mediation.objects.filter(complaint=complaint).first()
            if record:
                execute(record, request.user, party, operation, request.data)
            else:
                if operation != "start" or party != "mediator" or complaint.status in CLOSED:
                    raise PermissionDenied()
                data = MediationInput(data=request.data)
                data.is_valid(raise_exception=True)
                disclosure = get_object_or_404(complaint.disclosures, pk=data.validated_data["disclosure"])
                record = Mediation.objects.create(complaint=complaint, disclosure=disclosure, officer=request.user)
                MediationEvent.objects.create(mediation=record, actor=request.user, action="start")
        return Response(status=201)


class SupplierMediationActions:
    @action(detail=True, methods=["get", "post"])
    def mediation(self, request, pk=None):
        disclosure = self.get_object()
        if request.method == "GET":
            return Response(view(Mediation.objects.filter(disclosure=disclosure).first(), "supplier"))
        with transaction.atomic():
            from apps.complaints.models import Complaint
            get_object_or_404(Complaint.objects.select_for_update(), pk=disclosure.complaint_id)
            mediation = get_object_or_404(Mediation.objects.select_related("complaint"), disclosure=disclosure)
            execute(mediation, request.user, "supplier", "decision", request.data)
        return Response(status=201)
