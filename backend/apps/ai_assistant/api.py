from urllib.error import URLError

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.accounts.security import quota_allows
from apps.casework.services import case_roles
from apps.complaints.services import visible_to
from .models import Suggestion
from .provider import available, suggest

ADVISORS = {Role.OFFICER, Role.SUPERVISOR, Role.INVESTIGATOR, Role.COMPLIANCE}


class SuggestionInput(serializers.Serializer):
    mode = serializers.ChoiceField(choices=Suggestion.Mode.choices)
    excerpt = serializers.CharField(max_length=8000)
    redacted = serializers.BooleanField()


class AdviceActions:
    @action(detail=True, methods=["get", "post"])
    def advice(self, request, reference=None):
        complaint = self.get_object()
        if not case_roles(request.user, complaint) & ADVISORS:
            raise PermissionDenied()
        if request.method == "GET":
            rows = complaint.suggestions.values("id", "mode", "model_name", "result", "decision", "created_at")
            page = self.paginate_queryset(rows)
            response = self.get_paginated_response(page)
            response.data["configured"] = available()
            return response
        if not available():
            return Response({"detail": "Institutional AI advisory is not configured."}, status=503)
        data = SuggestionInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        if not values["redacted"]:
            raise ValidationError("Confirm that you reviewed and redacted the excerpt.")
        if not quota_allows("advice", request.user.pk, 10):
            return Response({"detail": "The advisory request limit has been reached."}, status=429)
        try:
            result = suggest(Suggestion.Mode(values["mode"]).label, values["excerpt"])
        except (URLError, OSError, ValueError, KeyError, TypeError):
            return Response({"detail": "The approved advisory service did not return a usable response."}, status=503)
        with transaction.atomic():
            complaint = get_object_or_404(visible_to(request.user).select_for_update(), reference=reference)
            if not case_roles(request.user, complaint) & ADVISORS:
                raise PermissionDenied()
            record = Suggestion.objects.create(
                complaint=complaint, author=request.user, mode=values["mode"], result=result,
                model_name=settings.ICPCMS_AI_MODEL, approval_identifier=settings.ICPCMS_AI_APPROVAL,
            )
        return Response({"id": record.pk}, status=201)

    @action(detail=True, methods=["post"], url_path=r"advice/(?P<suggestion_id>[0-9]{1,18})/review")
    def review_advice(self, request, reference=None, suggestion_id=None):
        decision = serializers.ChoiceField(choices=("accepted", "discarded")).run_validation(request.data.get("decision"))
        with transaction.atomic():
            complaint = get_object_or_404(visible_to(request.user).select_for_update(), reference=reference)
            if Role.SUPERVISOR not in case_roles(request.user, complaint):
                raise PermissionDenied()
            record = get_object_or_404(complaint.suggestions.select_for_update(), pk=suggestion_id)
            if record.decision:
                raise ValidationError("This suggestion has already been reviewed.")
            record.decision = decision
            record.reviewer = request.user
            record.decided_at = timezone.now()
            record.save(update_fields=["decision", "reviewer", "decided_at"])
        return Response(status=204)
