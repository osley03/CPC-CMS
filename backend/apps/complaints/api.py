from datetime import timedelta
from zoneinfo import ZoneInfo
import csv

from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import filters, mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema

from apps.accounts.models import Role
from apps.accounts.access import has_administrator_permission
from apps.ai_assistant.api import ADVISORS, AdviceActions
from apps.casework.api import CaseworkActions
from apps.casework.assessment import AssessmentActions
from apps.casework.investigations import INVESTIGATION_ROLES, InvestigationActions
from apps.casework.remedies import RemedyActions
from apps.casework.scheduling import SchedulingActions
from apps.casework.services import CLOSED, STAFF_ACTIONS, case_roles
from apps.evidence.api import EvidenceActions
from apps.partners.api import StaffDisclosureActions
from apps.legal.api import LEGAL_ROLES, LegalActions
from apps.mediation.api import MediationActions
from .acknowledgement import AcknowledgementActions, ComplaintSummaryActions
from .drafts import DraftActions
from .management_api import ManagementActions
from .conflicts import ConflictActions
from .approvals import ApprovalActions
from .intake import IntakeActions
from .models import Complaint, Status
from .services import allowed_actions, submit, transition, visible_to


class ComplaintSerializer(serializers.ModelSerializer):
    assigned_administrator = serializers.CharField(source="officer.username", read_only=True, allow_null=True)
    class Meta:
        model = Complaint
        fields = ["reference", "subject", "supplier", "description", "requested_remedy", "province",
                  "status", "source", "due_at", "created_at", "updated_at", "assigned_administrator"]
        read_only_fields = ["reference", "status", "source", "due_at", "created_at", "updated_at"]

    description = serializers.CharField(max_length=12000)
    requested_remedy = serializers.CharField(max_length=4000)

    def create(self, validated_data):
        return submit(self.context["request"].user, validated_data)


class TransitionSerializer(serializers.Serializer):
    target = serializers.ChoiceField(choices=Status.choices)
    note = serializers.CharField(max_length=4000, required=False, allow_blank=True)
    officer = serializers.IntegerField(min_value=1, required=False)
    public_summary = serializers.CharField(max_length=4000, required=False, allow_blank=True)


class ComplaintViewSet(ApprovalActions, InvestigationActions, AssessmentActions, MediationActions, LegalActions, SchedulingActions, AdviceActions, AcknowledgementActions, ComplaintSummaryActions, IntakeActions, RemedyActions, ManagementActions, ConflictActions, StaffDisclosureActions, DraftActions, EvidenceActions, CaseworkActions, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = ComplaintSerializer
    lookup_field = "reference"
    lookup_value_regex = "[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
    filter_backends = [filters.SearchFilter]
    search_fields = ["subject", "supplier", "description"]

    def get_queryset(self):
        if not self.request.user.is_authenticated:
            return Complaint.objects.none()
        return visible_to(self.request.user)

    def filter_queryset(self, queryset):
        if self.action not in {"list", "export"}:
            return queryset
        status = self.request.query_params.get("status")
        if status:
            if status not in Status.values:
                raise ValidationError({"status": "Unknown status."})
            queryset = queryset.filter(status=status)
        reference = self.request.query_params.get("reference", "").strip()
        if reference:
            # PostgreSQL renders UUID values with their separators.  Preserve the
            # submitted reference so full and partial reference searches work.
            queryset = queryset.filter(reference__icontains=reference)
        queryset = super().filter_queryset(queryset)
        ordering = self.request.query_params.get("ordering", "-created_at")
        permitted_ordering = {
            "created_at", "-created_at", "updated_at", "-updated_at",
            "subject", "-subject", "supplier", "-supplier", "status", "-status",
        }
        if ordering not in permitted_ordering:
            raise ValidationError({"ordering": "Choose a supported sort order."})
        return queryset.order_by(ordering, "-pk")

    def perform_create(self, serializer):
        if not self.request.user.grants.filter(role=Role.CONSUMER).exists():
            raise PermissionDenied()
        serializer.save()

    def retrieve(self, request, *args, **kwargs):
        complaint = self.get_object()
        actions = allowed_actions(request.user, complaint)
        officers = []
        if Status.ASSIGNED in actions:
            officers = list(get_user_model().objects.filter(
                is_active=True, grants__role=Role.ADMIN
            ).order_by("username").values("id", "username"))
        case_access = case_roles(request.user, complaint)
        staff_reader = bool(case_access & STAFF_ACTIONS.keys())
        timeline_fields = ["after", "created_at", "public_summary"]
        if staff_reader:
            timeline_fields += ["note", "actor__username", "officer__username"]
        return Response({
            **self.get_serializer(complaint).data,
            "assigned_administrator": complaint.officer.username if complaint.officer_id else None,
            "submission_details": complaint.submission_details,
            "can_read_disclosures": staff_reader,
            "can_read_investigation": bool(case_access & INVESTIGATION_ROLES),
            "can_read_assessments": bool(case_access & {Role.INTAKE, Role.SUPERVISOR}),
            "can_access_legal": bool(case_access & LEGAL_ROLES),
            "can_access_mediation": bool(case_access & {Role.CONSUMER, Role.SUPERVISOR, Role.MEDIATOR}),
            "can_use_advice": bool(case_access & ADVISORS),
            "can_review_advice": Role.SUPERVISOR in case_access,
            "can_control": bool(case_access & {Role.MANAGER, Role.SUPERVISOR}),
            "can_disclose": complaint.status not in CLOSED and bool(case_roles(request.user, complaint) & {Role.OFFICER, Role.SUPERVISOR}),
            "actions": actions,
            "officers": officers,
            "timeline": list(complaint.events.values(*timeline_fields)),
        })

    @extend_schema(request=TransitionSerializer, responses=ComplaintSerializer)
    @action(detail=True, methods=["post"])
    def advance(self, request, reference=None):
        complaint = self.get_object()
        data = TransitionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        updated = transition(request.user, complaint.reference, **data.validated_data)
        return Response(self.get_serializer(updated).data)

    @action(detail=False, methods=["get"])
    def metrics(self, request):
        now = timezone.now()
        return Response(self.get_queryset().aggregate(
            total=Count("pk"),
            submitted=Count("pk", filter=Q(status=Status.SUBMITTED)),
            active=Count("pk", filter=~Q(status__in=[Status.CLOSED, Status.REJECTED])),
            resolved=Count("pk", filter=Q(status=Status.VERIFIED)),
            closed=Count("pk", filter=Q(status=Status.CLOSED)),
            unassigned=Count("pk", filter=Q(officer__isnull=True, status__in=[Status.ACCEPTED, Status.ASSIGNED])),
            overdue=Count("pk", filter=(Q(due_at__lt=timezone.localdate()) & ~Q(status__in=[Status.CLOSED, Status.REJECTED])) |
                                           Q(casework__kind="task", casework__due_at__lt=now,
                                             casework__completed_at__isnull=True, casework__cancelled_at__isnull=True), distinct=True),
        ))

    @action(detail=False, methods=["get"])
    def export(self, request):
        if not has_administrator_permission(request.user, "complaint_operations"):
            raise PermissionDenied()
        rows = self.filter_queryset(self.get_queryset()).select_related("consumer", "officer")[:10_000]
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="icpcms-complaints.csv"'
        writer = csv.writer(response)
        writer.writerow(["Reference", "Subject", "Consumer", "Supplier", "Province", "Assigned administrator", "Status", "Target date", "Submitted", "Last updated"])
        for complaint in rows:
            writer.writerow([complaint.reference, complaint.subject, complaint.consumer.username, complaint.supplier, complaint.province,
                             complaint.officer.username if complaint.officer_id else "", complaint.status, complaint.due_at or "",
                             complaint.created_at.isoformat(), complaint.updated_at.isoformat()])
        return response

    @action(detail=False, methods=["get"])
    def dashboard(self, request):
        today = timezone.localdate()
        end = parse_date(request.query_params.get("end", "")) or today
        start = parse_date(request.query_params.get("start", "")) or end - timedelta(days=29)
        if start > end or end > today or end - start > timedelta(days=366):
            raise ValidationError({"date_range": "Choose a historical range of at most 367 days."})
        cases = self.get_queryset().filter(created_at__date__range=(start, end))
        return Response({
            "start": start,
            "end": end,
            "by_status": list(cases.values("status").annotate(count=Count("pk")).order_by("status")),
            "by_province": list(cases.values("province").annotate(count=Count("pk")).order_by("province")),
            "daily": list(cases.annotate(day=TruncDate("created_at", tzinfo=ZoneInfo("Africa/Harare")))
                          .values("day").annotate(count=Count("pk")).order_by("day")),
        })
