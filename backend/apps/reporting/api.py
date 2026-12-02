from datetime import timedelta
from zoneinfo import ZoneInfo

from django.db.models import Avg, Count, Q
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Province, Role
from apps.accounts.access import has_administrator_permission
from apps.casework.models import Entry, Survey
from apps.complaints.models import Complaint, Status
from .downloads import export
from .models import ReportAccess


class Filters(serializers.Serializer):
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)
    province = serializers.ChoiceField(choices=Province.choices, required=False)
    download = serializers.ChoiceField(choices=("csv", "xlsx", "pdf"), required=False)

    def validate(self, attrs):
        today = timezone.localdate()
        end = attrs.setdefault("end", today)
        start = attrs.setdefault("start", end - timedelta(days=29))
        if start > end or end > today or end - start > timedelta(days=366):
            raise ValidationError("Select a historical reporting period of at most 367 days.")
        return attrs


class OperationsReport(APIView):
    def get(self, request):
        grants = request.user.grants.all()
        nationwide = (has_administrator_permission(request.user, "reporting") or
                      grants.filter(role=Role.EXECUTIVE).exists())
        provinces = list(grants.filter(role__in=[Role.MANAGER, Role.SUPERVISOR]).exclude(
            province="",
        ).values_list("province", flat=True))
        if not nationwide and not provinces:
            raise PermissionDenied()
        data = Filters(data=request.query_params)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        start, end = values["start"], values["end"]
        requested_province = values.get("province")
        if requested_province and not (nationwide or requested_province in provinces):
            raise PermissionDenied()
        scoped = Complaint.objects.all()
        if not nationwide:
            scoped = scoped.filter(province__in=provinces)
        if requested_province:
            scoped = scoped.filter(province=requested_province)
        cases = scoped.filter(created_at__date__range=(start, end))
        active_status = ~Q(status__in=[Status.CLOSED, Status.REJECTED])
        totals = cases.aggregate(
            received=Count("pk"), active=Count("pk", filter=active_status),
            rejected=Count("pk", filter=Q(status=Status.REJECTED)),
            closed=Count("pk", filter=Q(status=Status.CLOSED)),
            remedy_verified=Count("pk", filter=Q(status__in=[Status.VERIFIED, Status.CLOSED])),
        )
        surveys = Survey.objects.filter(complaint__in=cases).aggregate(
            responses=Count("pk"), overall=Avg("overall"), communication=Avg("communication"),
            resolution=Avg("resolution"),
        )
        now = timezone.now()
        past_due_cases = Entry.objects.filter(complaint__in=cases.filter(active_status), kind=Entry.Kind.TASK,
                                             due_at__lt=now, completed_at__isnull=True, cancelled_at__isnull=True).values("complaint_id").distinct().count()
        provincial = list(cases.values("province").annotate(received=Count("pk")).order_by("province"))
        daily = list(cases.annotate(day=TruncDate("created_at", tzinfo=ZoneInfo("Africa/Harare")))
                     .values("day").annotate(received=Count("pk")).order_by("day"))
        ReportAccess.objects.create(actor=request.user, report_key="operations", parameters=dict(data.data))
        report = {
            "start": start, "end": end, "province": requested_province, "totals": totals, "surveys": surveys,
            "cases_with_past_due_task_dates": past_due_cases, "provincial": provincial, "daily": daily,
        }
        if values.get("download"):
            return export(report, values["download"])
        return Response(report)
