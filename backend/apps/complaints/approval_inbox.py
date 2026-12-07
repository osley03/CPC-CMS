from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied

from apps.accounts.access import has_administrator_permission
from .models import ApprovalRequest


class ApprovalInbox(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not has_administrator_permission(request.user, "complaint_operations"):
            raise PermissionDenied()
        requests = ApprovalRequest.objects.select_related("complaint", "requested_by", "decided_by").order_by("state", "-created_at")[:200]
        return Response({"results": [{
            "id": item.pk, "reference": str(item.complaint.reference), "subject": item.complaint.subject,
            "kind": item.kind, "state": item.state, "reason": item.reason,
            "requested_by": item.requested_by.username, "decision_reason": item.decision_reason,
            "decided_by": item.decided_by.username if item.decided_by else None, "created_at": item.created_at,
        } for item in requests]})
