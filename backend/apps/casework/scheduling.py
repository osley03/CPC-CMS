from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.complaints.services import visible_to
from .models import Entry, ScheduleEvent
from .services import CLOSED, STAFF_ACTIONS, case_roles


def validate_appointment(complaint, staff_id, start, end, *, omit=None):
    if not start or not end or end <= start:
        raise ValidationError("The appointment end must follow the start.")
    if start < timezone.now():
        raise ValidationError("Choose a future appointment time.")
    participants = {staff_id, complaint.consumer_id}
    # Cross-case scheduling requests for either participant acquire the same user locks.
    list(get_user_model().objects.filter(pk__in=participants).order_by("pk").select_for_update())
    overlaps = Entry.objects.filter(
        kind=Entry.Kind.APPOINTMENT, due_at__lt=end, end_at__gt=start, cancelled_at__isnull=True,
    ).filter(Q(author_id__in=participants) | Q(complaint__consumer_id__in=participants))
    if omit:
        overlaps = overlaps.exclude(pk=omit)
    if overlaps.exists():
        raise ValidationError("A participant has a conflicting appointment.")


def schedule_allowed(entry, roles, user):
    if user.pk == entry.author_id:
        return True
    if not roles & STAFF_ACTIONS.keys():
        return False
    return bool(roles & {Role.SUPERVISOR, Role.MANAGER})


class ScheduleInput(serializers.Serializer):
    operation = serializers.ChoiceField(choices=ScheduleEvent.Operation.choices)
    reason = serializers.CharField(max_length=4000)
    due_at = serializers.DateTimeField(required=False)
    end_at = serializers.DateTimeField(required=False)


class SchedulingActions:
    @action(detail=True, methods=["post"], url_path=r"activity/(?P<entry_id>[0-9]{1,18})/schedule")
    def schedule(self, request, reference=None, entry_id=None):
        data = ScheduleInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        operation = values["operation"]
        with transaction.atomic():
            complaint = get_object_or_404(visible_to(request.user).select_for_update(), reference=reference)
            entry = get_object_or_404(complaint.casework, pk=entry_id, kind__in=[Entry.Kind.TASK, Entry.Kind.APPOINTMENT])
            if complaint.status in CLOSED or not schedule_allowed(entry, case_roles(request.user, complaint), request.user):
                raise PermissionDenied()
            if entry.completed_at or entry.cancelled_at:
                raise ValidationError("This activity has already been finalised.")
            previous = entry.due_at
            if operation == ScheduleEvent.Operation.RESCHEDULE:
                due = values.get("due_at")
                if not due:
                    raise ValidationError("Enter a new date and time.")
                end = values.get("end_at")
                if entry.kind == Entry.Kind.APPOINTMENT:
                    validate_appointment(complaint, entry.author_id, due, end, omit=entry.pk)
                    entry.end_at = end
                entry.due_at = due
            elif operation == ScheduleEvent.Operation.CANCEL:
                entry.cancelled_at = timezone.now()
            else:
                entry.completed_at = timezone.now()
            entry.save(update_fields=["due_at", "end_at", "completed_at", "cancelled_at"])
            ScheduleEvent.objects.create(entry=entry, actor=request.user, operation=operation,
                                         reason=values["reason"], previous_due_at=previous, current_due_at=entry.due_at)
        return Response(status=204)
