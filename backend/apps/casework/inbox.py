from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Q

from apps.accounts.models import Role
from apps.complaints.services import visible_to
from .models import Entry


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
        if queue == "summary":
            # Completed and cancelled records are history, not outstanding work.
            open_entries = entries.filter(cancelled_at__isnull=True).filter(
                Q(kind__in=[Entry.Kind.MESSAGE, Entry.Kind.REQUEST, Entry.Kind.RESPONSE,
                             Entry.Kind.APPOINTMENT, Entry.Kind.REMEDY, Entry.Kind.REVIEW,
                             Entry.Kind.REOPEN]) |
                Q(kind=Entry.Kind.TASK, completed_at__isnull=True)
            )
            return Response({
                name: open_entries.filter(kind__in=kinds).count()
                for name, kinds in self.kind_groups.items()
            })
        kinds = self.kind_groups.get(queue)
        if kinds is None:
            return Response({"detail": "Unknown work queue."}, status=404)
        entries = entries.filter(kind__in=kinds).select_related("complaint", "author").order_by("-created_at")[:100]
        return Response({"results": [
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
            }
            for entry in entries
        ]})
