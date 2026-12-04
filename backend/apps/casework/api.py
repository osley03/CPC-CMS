from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.complaints.services import visible_to
from .models import Entry, Receipt, Survey
from .scheduling import schedule_allowed, validate_appointment
from .services import CLOSED, CONSUMER_OUTCOMES, add_entry, capabilities, case_roles, entries_for, task_assignees


class EntryInput(serializers.Serializer):
    kind = serializers.ChoiceField(choices=Entry.Kind.choices)
    subject = serializers.CharField(max_length=180)
    body = serializers.CharField(max_length=12000)
    destination = serializers.CharField(max_length=180, required=False, allow_blank=True)
    due_at = serializers.DateTimeField(required=False, allow_null=True)
    end_at = serializers.DateTimeField(required=False, allow_null=True)
    reply_to = serializers.IntegerField(min_value=1, required=False)
    assigned_to = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.filter(is_active=True), required=False, allow_null=True)
    priority = serializers.ChoiceField(choices=Entry.TaskPriority.choices, required=False, default=Entry.TaskPriority.NORMAL)


class EntryDisplay(serializers.ModelSerializer):
    mine = serializers.SerializerMethodField()
    unread = serializers.SerializerMethodField()
    answered = serializers.BooleanField(read_only=True)
    can_schedule = serializers.SerializerMethodField()
    def get_can_schedule(self, entry) -> bool:
        return (entry.kind in {Entry.Kind.TASK, Entry.Kind.APPOINTMENT} and not (entry.completed_at or entry.cancelled_at)
                and self.context["complaint_status"] not in CLOSED
                and schedule_allowed(entry, self.context["roles"], self.context["request"].user))
    reply_to = serializers.IntegerField(source="reply_to_id", allow_null=True)
    assigned_to = serializers.SerializerMethodField()

    def get_assigned_to(self, entry):
        if not entry.assigned_to_id:
            return None
        return {"id": entry.assigned_to_id, "username": entry.assigned_to.username}

    def get_mine(self, entry) -> bool:
        return entry.author_id == self.context["request"].user.pk

    def get_unread(self, entry) -> bool:
        return not (self.get_mine(entry) or entry.read_by_user)

    class Meta:
        model = Entry
        fields = ("id", "kind", "subject", "body", "destination", "due_at", "end_at", "completed_at", "cancelled_at", "can_schedule", "reply_to", "assigned_to", "task_status", "priority", "completion_note",
                  "created_at", "mine", "unread", "answered", "consumer_visible")


class SurveyInput(serializers.Serializer):
    overall = serializers.IntegerField(min_value=1, max_value=5)
    communication = serializers.IntegerField(min_value=1, max_value=5)
    resolution = serializers.IntegerField(min_value=1, max_value=5)
    comments = serializers.CharField(max_length=4000, required=False, allow_blank=True)


class ReceiptInput(serializers.Serializer):
    entry = serializers.IntegerField(min_value=1)


class CaseworkActions:
    @action(detail=True, methods=["get", "post"])
    def activity(self, request, reference=None):
        if request.method == "POST":
            data = EntryInput(data=request.data)
            data.is_valid(raise_exception=True)
            with transaction.atomic():
                complaint = get_object_or_404(visible_to(request.user).select_for_update(), reference=reference)
                roles = case_roles(request.user, complaint)
                values = data.validated_data
                if values["kind"] == Entry.Kind.APPOINTMENT and Entry.Kind.APPOINTMENT in capabilities(complaint, roles):
                    validate_appointment(complaint, request.user.pk, values.get("due_at"), values.get("end_at"))
                entry = add_entry(complaint, request.user, roles, values)
            return Response({"id": entry.pk}, status=201)

        complaint = self.get_object()
        roles = case_roles(request.user, complaint)
        entries = entries_for(complaint, roles).annotate(
            read_by_user=Exists(Receipt.objects.filter(entry_id=OuterRef("pk"), user=request.user)),
            answered=Exists(Entry.objects.filter(reply_to_id=OuterRef("pk"), kind=Entry.Kind.RESPONSE)),
        )
        requested_kinds = [kind for kind in request.query_params.get("kind", "").split(",") if kind]
        if requested_kinds:
            invalid_kinds = set(requested_kinds) - set(Entry.Kind.values)
            if invalid_kinds:
                raise ValidationError({"kind": "Choose valid activity types."})
            entries = entries.filter(kind__in=requested_kinds)
        page = self.paginate_queryset(entries)
        results = EntryDisplay(page, many=True, context={"request": request, "roles": roles, "complaint_status": complaint.status})
        response = self.get_paginated_response(results.data)
        response.data.update({
            "actions": capabilities(complaint, roles),
            "unread": entries.filter(read_by_user=False, consumer_visible=True).exclude(author=request.user).count(),
            "open_requests": list(entries.filter(kind=Entry.Kind.REQUEST, answered=False).values("id", "subject")[:100]),
            "can_survey": Role.CONSUMER in roles and complaint.status in CONSUMER_OUTCOMES
            and not Survey.objects.filter(complaint=complaint).exists(),
            "task_assignees": ([{"id": user.pk, "username": user.username} for user in task_assignees(complaint)]
                               if Entry.Kind.TASK in capabilities(complaint, roles) else []),
        })
        return response

    @action(detail=True, methods=["post"], url_path="activity-read")
    def activity_read(self, request, reference=None):
        complaint = self.get_object()
        data = ReceiptInput(data=request.data)
        data.is_valid(raise_exception=True)
        entry = get_object_or_404(entries_for(complaint, case_roles(request.user, complaint)),
                                  pk=data.validated_data["entry"], consumer_visible=True)
        Receipt.objects.get_or_create(entry=entry, user=request.user)
        return Response(status=204)

    @action(detail=True, methods=["post"])
    def survey(self, request, reference=None):
        data = SurveyInput(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            complaint = get_object_or_404(visible_to(request.user).select_for_update(), reference=reference)
            if Role.CONSUMER not in case_roles(request.user, complaint) or complaint.status not in CONSUMER_OUTCOMES:
                raise PermissionDenied()
            _, created = Survey.objects.get_or_create(
                complaint=complaint, defaults={"consumer": request.user, **data.validated_data},
            )
            if not created:
                raise ValidationError({"detail": "Feedback has already been submitted for this complaint."})
        return Response(status=201)
