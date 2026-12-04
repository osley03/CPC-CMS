from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.complaints.models import Status
from .models import Entry, TaskEscalation
from apps.notifications.services import record_notice

REVIEWERS = (Role.SUPERVISOR, Role.MANAGER)
FINAL = (Status.CLOSED, Status.REJECTED)


def overdue_tasks(cutoff):
    return Entry.objects.filter(
        kind=Entry.Kind.TASK, due_at__lte=cutoff, completed_at__isnull=True, cancelled_at__isnull=True,
    ).exclude(complaint__status__in=FINAL)


def escalate_overdue_tasks():
    cutoff = timezone.now() - timedelta(hours=settings.ICPCMS_ESCALATION_GRACE_HOURS)
    candidates = overdue_tasks(cutoff).filter(task_escalation__isnull=True)
    task_ids = list(candidates.order_by("due_at", "pk").values_list("pk", flat=True)[:100])
    for task_id in task_ids:
        with transaction.atomic():
            task = overdue_tasks(cutoff).select_for_update(of=("self",)).filter(pk=task_id).first()
            if task:
                escalation, created = TaskEscalation.objects.get_or_create(task=task, defaults={"due_at": task.due_at})
                if created and task.assigned_to_id:
                    record_notice(task.complaint, task.assigned_to, f"Overdue task: {task.subject}")


class EscalationSerializer(serializers.ModelSerializer):
    reference = serializers.UUIDField(source="task.complaint.reference")
    subject = serializers.CharField(source="task.subject")
    province = serializers.CharField(source="task.complaint.province")

    class Meta:
        model = TaskEscalation
        fields = ("id", "reference", "subject", "province", "due_at", "created_at", "resolved_at", "resolution")


class Resolution(serializers.Serializer):
    resolution = serializers.CharField(max_length=4000)


class Escalations(viewsets.ReadOnlyModelViewSet):
    serializer_class = EscalationSerializer

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return TaskEscalation.objects.none()
        grants = user.grants.filter(role__in=REVIEWERS).exclude(province="")
        if not grants.exists():
            raise PermissionDenied()
        return TaskEscalation.objects.filter(task__complaint__province__in=grants.values("province")).select_related(
            "task", "task__complaint",
        )

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        data = Resolution(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            event = get_object_or_404(self.get_queryset().select_for_update(of=("self",)), pk=pk)
            if event.resolved_at:
                raise ValidationError("This escalation has already been resolved.")
            event.resolved_at = timezone.now()
            event.resolved_by = request.user
            event.resolution = data.validated_data["resolution"]
            event.save(update_fields=["resolved_at", "resolved_by", "resolution"])
        return Response(self.get_serializer(event).data)
