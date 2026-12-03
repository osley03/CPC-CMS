from django.db import transaction
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.accounts.access import has_administrator_permission
from .models import ConflictDeclaration


class ConflictInput(serializers.Serializer):
    details = serializers.CharField(max_length=4000)
    recuse = serializers.BooleanField(default=True)


class ConflictActions:
    @action(detail=True, methods=["get", "post"])
    def conflicts(self, request, reference=None):
        complaint = self.get_object()
        if not has_administrator_permission(request.user, "complaint_operations"):
            raise PermissionDenied()
        if request.method == "GET":
            return Response({"results": list(complaint.conflicts.select_related("administrator").values(
                "id", "administrator__username", "details", "recused_at", "created_at",
            ))})
        data = ConflictInput(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            record, _ = ConflictDeclaration.objects.update_or_create(
                complaint=complaint, administrator=request.user,
                defaults={"details": data.validated_data["details"], "recused_at": None},
            )
            if data.validated_data["recuse"]:
                from django.utils import timezone
                record.recused_at = timezone.now()
                record.save(update_fields=["recused_at", "updated_at"])
        return Response({"id": record.pk, "recused_at": record.recused_at})
