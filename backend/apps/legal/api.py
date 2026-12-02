from io import BytesIO
from xml.sax.saxutils import escape

from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.accounts.access import has_administrator_permission
from apps.casework.services import CLOSED, case_roles
from apps.complaints.services import visible_to
from .models import LegalNotice, LegalRecord, NoticeEvent, NoticeTemplate

LEGAL_ROLES = {Role.LEGAL, Role.SUPERVISOR}


class LegalRecordSerializer(serializers.ModelSerializer):
    details = serializers.CharField(max_length=12000)

    class Meta:
        model = LegalRecord
        fields = ("id", "kind", "subject", "details", "provisions", "destination", "deadline", "created_at")
        read_only_fields = ("created_at",)

    def validate(self, values):
        if values["kind"] in {LegalRecord.Kind.COURT, LegalRecord.Kind.REGULATOR} and not values.get("destination"):
            raise ValidationError({"destination": "Record the referral destination."})
        return values


class TemplateSerializer(serializers.ModelSerializer):
    preamble = serializers.CharField(max_length=16000)

    class Meta:
        model = NoticeTemplate
        fields = ("id", "name", "version", "preamble", "approved_at")
        read_only_fields = ("approved_at",)


class NoticeSerializer(serializers.ModelSerializer):
    body = serializers.CharField(max_length=12000)
    template_name = serializers.CharField(source="template.name", read_only=True)
    template_version = serializers.IntegerField(source="template.version", read_only=True)

    class Meta:
        model = LegalNotice
        fields = ("id", "reference", "template", "template_name", "template_version", "recipient", "subject",
                  "body", "status", "created_at")
        read_only_fields = ("reference", "status", "created_at")


class NoticeDecision(serializers.Serializer):
    operation = serializers.ChoiceField(choices=("approve", "reject", "issue"))
    reason = serializers.CharField(max_length=4000)


class Templates(mixins.CreateModelMixin, viewsets.ReadOnlyModelViewSet):
    queryset = NoticeTemplate.objects.all()
    serializer_class = TemplateSerializer

    def get_queryset(self):
        if not self.request.user.is_authenticated:
            return NoticeTemplate.objects.none()
        if not (self.request.user.grants.filter(role=Role.LEGAL).exists() or has_administrator_permission(self.request.user, "legal")):
            raise PermissionDenied()
        return self.queryset

    def perform_create(self, serializer):
        if not has_administrator_permission(self.request.user, "legal"):
            raise PermissionDenied()
        serializer.save(approved_by=self.request.user)


class LegalActions:
    def legal_case(self, user, reference):
        case = get_object_or_404(visible_to(user).select_for_update(), reference=reference)
        roles = case_roles(user, case)
        if not roles & LEGAL_ROLES:
            raise PermissionDenied()
        return case, roles

    @action(detail=True, methods=["get", "post"], url_path="legal-records")
    def legal_records(self, request, reference=None):
        if request.method == "GET":
            case = self.get_object()
            roles = case_roles(request.user, case)
            if not roles & LEGAL_ROLES:
                raise PermissionDenied()
            page = self.paginate_queryset(case.legal_records.all())
            result = self.get_paginated_response(LegalRecordSerializer(page, many=True).data)
            result.data["can_write"] = Role.LEGAL in roles and case.status not in CLOSED
            return result
        data = LegalRecordSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            case, roles = self.legal_case(request.user, reference)
            if Role.LEGAL not in roles or case.status in CLOSED:
                raise PermissionDenied()
            data.save(complaint=case, officer=request.user)
        return Response(data.data, status=201)

    @action(detail=True, methods=["get", "post"], url_path="legal-notices")
    def legal_notices(self, request, reference=None):
        if request.method == "GET":
            case = self.get_object()
            roles = case_roles(request.user, case)
            if not roles & LEGAL_ROLES:
                raise PermissionDenied()
            page = self.paginate_queryset(case.legal_notices.select_related("template"))
            result = self.get_paginated_response(NoticeSerializer(page, many=True).data)
            result.data.update(can_draft=Role.LEGAL in roles and case.status not in CLOSED,
                               can_approve=Role.SUPERVISOR in roles and case.status not in CLOSED)
            return result
        data = NoticeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            case, roles = self.legal_case(request.user, reference)
            if Role.LEGAL not in roles or case.status in CLOSED:
                raise PermissionDenied()
            notice = data.save(complaint=case, author=request.user)
            NoticeEvent.objects.create(notice=notice, actor=request.user, operation="draft", reason="")
        return Response(data.data, status=201)

    @action(detail=True, methods=["post"], url_path=r"legal-notices/(?P<notice_id>[0-9]{1,18})/decision")
    def legal_notice_decision(self, request, reference=None, notice_id=None):
        data = NoticeDecision(data=request.data)
        data.is_valid(raise_exception=True)
        operation = data.validated_data["operation"]
        with transaction.atomic():
            case, roles = self.legal_case(request.user, reference)
            notice = get_object_or_404(case.legal_notices, pk=notice_id)
            if case.status in CLOSED:
                raise PermissionDenied()
            if operation == "issue":
                if Role.LEGAL not in roles or notice.status != LegalNotice.Status.APPROVED:
                    raise PermissionDenied("A legal officer can record issuance only for an approved notice.")
                notice.status = LegalNotice.Status.ISSUED
            else:
                if Role.SUPERVISOR not in roles or notice.author_id == request.user.pk:
                    raise PermissionDenied("A separate supervisor must review the notice.")
                if notice.status != LegalNotice.Status.DRAFTED:
                    raise ValidationError("This notice has already been reviewed.")
                notice.status = LegalNotice.Status.APPROVED if operation == "approve" else LegalNotice.Status.REJECTED
            notice.save(update_fields=["status"])
            NoticeEvent.objects.create(notice=notice, actor=request.user, **data.validated_data)
        return Response(NoticeSerializer(notice).data)

    @action(detail=True, methods=["get"], url_path=r"legal-notices/(?P<notice_id>[0-9]{1,18})/download")
    def legal_notice_download(self, request, reference=None, notice_id=None):
        case = self.get_object()
        if not case_roles(request.user, case) & LEGAL_ROLES:
            raise PermissionDenied()
        notice = get_object_or_404(case.legal_notices, pk=notice_id, status__in=[
            LegalNotice.Status.APPROVED, LegalNotice.Status.ISSUED,
        ])
        styles = getSampleStyleSheet()
        buffer = BytesIO()
        content = [Paragraph("ICPCMS", styles["Heading2"]), Paragraph(escape(notice.subject), styles["Title"])]
        for text in (str(notice.reference), notice.get_status_display(), notice.recipient, notice.template.preamble, notice.body):
            content.extend([Paragraph(escape(text).replace("\n", "<br/>"), styles["BodyText"]), Spacer(1, 10)])
        SimpleDocTemplate(buffer, title="ICPCMS legal notice").build(content)
        buffer.seek(0)
        NoticeEvent.objects.create(notice=notice, actor=request.user, operation="download", reason="")
        return FileResponse(buffer, as_attachment=True, filename=f"notice-{notice.reference}.pdf", content_type="application/pdf")
