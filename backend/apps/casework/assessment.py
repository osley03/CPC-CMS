from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.complaints.models import Status
from apps.complaints.services import visible_to
from .models import Assessment


class AssessmentSerializer(serializers.ModelSerializer):
    rationale = serializers.CharField(max_length=4000)

    class Meta:
        model = Assessment
        fields = ("id", "jurisdiction", "eligibility", "risk", "rationale", "created_at")
        read_only_fields = ("id", "created_at")


def assessment_roles(user, complaint):
    if user.grants.filter(role=Role.ADMIN).exists():
        return {Role.INTAKE, Role.SUPERVISOR}
    return set(user.grants.filter(
        province=complaint.province, role__in=[Role.INTAKE, Role.SUPERVISOR],
    ).values_list("role", flat=True))


class AssessmentActions:
    @action(detail=True, methods=["get", "post"])
    def assessments(self, request, reference=None):
        if request.method == "GET":
            complaint = self.get_object()
            roles = assessment_roles(request.user, complaint)
            if not roles:
                raise PermissionDenied()
            page = self.paginate_queryset(complaint.assessments.all())
            result = self.get_paginated_response(AssessmentSerializer(page, many=True).data)
            result.data["can_record"] = Role.INTAKE in roles and complaint.status == Status.SUBMITTED
            return result
        data = AssessmentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            complaint = get_object_or_404(visible_to(request.user).select_for_update(), reference=reference)
            if Role.INTAKE not in assessment_roles(request.user, complaint) or complaint.status != Status.SUBMITTED:
                raise PermissionDenied("Only scoped intake staff can assess a submitted complaint.")
            data.save(complaint=complaint, actor=request.user)
        return Response(data.data, status=201)
