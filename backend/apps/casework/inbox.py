from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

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
        kinds = self.kind_groups.get(queue)
        if kinds is None:
            return Response({"detail": "Unknown work queue."}, status=404)
        entries = Entry.objects.filter(complaint__in=visible_to(request.user), kind__in=kinds)
        if not request.user.grants.filter(role=Role.ADMIN).exists():
            entries = entries.filter(consumer_visible=True)
        entries = entries.select_related("complaint", "author").order_by("-created_at")[:100]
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
