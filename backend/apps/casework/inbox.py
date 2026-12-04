from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Q

from apps.accounts.models import Role
from apps.accounts.access import has_administrator_permission
from apps.complaints.models import Status
from apps.complaints.services import visible_to
from .models import Entry, Remedy


class CaseworkInbox(APIView):
    permission_classes = [IsAuthenticated]
    kind_groups = {
        "messages": [Entry.Kind.MESSAGE, Entry.Kind.REQUEST, Entry.Kind.RESPONSE],
        "tasks": [Entry.Kind.TASK, Entry.Kind.REQUEST, Entry.Kind.REVIEW, Entry.Kind.REOPEN],
        "appointments": [Entry.Kind.APPOINTMENT],
        "outcomes": [Entry.Kind.REMEDY, Entry.Kind.REVIEW, Entry.Kind.REOPEN],
    }

    def get(self, request, queue):
        entries = Entry.objects.filter(complaint__in=visible_to(request.user))
        if not request.user.grants.filter(role=Role.ADMIN).exists():
            entries = entries.filter(consumer_visible=True)
        if queue == "priority":
            if not has_administrator_permission(request.user, "complaint_operations"):
                return Response({"results": []})
            from django.utils import timezone
            cases = visible_to(request.user)
            unassigned = cases.filter(officer__isnull=True, status__in=[Status.SUBMITTED, Status.ACCEPTED])
            overdue = cases.filter(due_at__lt=timezone.localdate()).exclude(status__in=[Status.CLOSED, Status.REJECTED])
            rows = []
            seen = set()
            for kind, source in (("overdue_complaint", overdue), ("unassigned_complaint", unassigned)):
                for complaint in source.order_by("due_at", "created_at")[:50]:
                    if complaint.pk in seen:
                        continue
                    seen.add(complaint.pk)
                    rows.append({
                        "id": -complaint.pk, "reference": str(complaint.reference), "subject": complaint.subject,
                        "body": f"{complaint.supplier} · {complaint.status.replace('_', ' ')}", "kind": kind,
                        "created_at": complaint.created_at, "due_at": complaint.due_at, "end_at": None,
                        "completed_at": None, "cancelled_at": None, "author": "System",
                    })
            return Response({"results": rows})
        if queue == "summary":
            # Completed and cancelled records are history, not outstanding work.
            open_entries = entries.filter(cancelled_at__isnull=True).filter(
                Q(kind__in=[Entry.Kind.MESSAGE, Entry.Kind.REQUEST, Entry.Kind.RESPONSE,
                             Entry.Kind.APPOINTMENT, Entry.Kind.REMEDY, Entry.Kind.REVIEW,
                             Entry.Kind.REOPEN]) |
                Q(kind=Entry.Kind.TASK, completed_at__isnull=True)
            )
            summary = {
                name: open_entries.filter(kind__in=kinds).count()
                for name, kinds in self.kind_groups.items()
            }
            summary["messages"] = open_entries.filter(
                kind__in=self.kind_groups["messages"], consumer_visible=True,
            ).exclude(author=request.user).exclude(receipts__user=request.user).distinct().count()
            return Response(summary)
        kinds = self.kind_groups.get(queue)
        if kinds is None:
            return Response({"detail": "Unknown work queue."}, status=404)
        entries = entries.filter(kind__in=kinds).select_related("complaint", "author", "assigned_to").order_by("-created_at")[:100]
        results = [
            {
                "id": entry.pk,
                "reference": str(entry.complaint.reference),
                "subject": entry.subject,
                "body": entry.body,
                "kind": entry.kind,
                "created_at": entry.created_at,
                "due_at": entry.due_at,
                "end_at": entry.end_at,
                "completed_at": entry.completed_at,
                "cancelled_at": entry.cancelled_at,
                "author": entry.author.username,
                "assigned_to": entry.assigned_to.username if entry.assigned_to_id else None,
                "task_status": entry.task_status,
                "priority": entry.priority,
                "completion_note": entry.completion_note,
            }
            for entry in entries
        ]
        if queue == "outcomes":
            remedies = Remedy.objects.filter(complaint__in=visible_to(request.user)).exclude(state=Remedy.State.ARCHIVED).select_related("complaint", "proposed_by")
            if not request.user.grants.filter(role=Role.ADMIN).exists():
                remedies = remedies.exclude(state=Remedy.State.PROPOSED)
            results.extend({
                "id": -remedy.pk, "reference": str(remedy.complaint.reference),
                "subject": f"{remedy.get_kind_display()} · {remedy.get_state_display()}",
                "body": remedy.description, "kind": "remedy", "created_at": remedy.created_at,
                "due_at": remedy.deadline, "end_at": None, "completed_at": remedy.verified_at,
                "cancelled_at": None, "author": remedy.proposed_by.username, "assigned_to": None,
                "task_status": "", "priority": "", "completion_note": "",
            } for remedy in remedies)
            results.sort(key=lambda row: row["created_at"], reverse=True)
        return Response({"results": results})
