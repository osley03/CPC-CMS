import hashlib
from pathlib import PureWindowsPath

from django.core.files.base import ContentFile
from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.casework.services import CLOSED, STAFF_ACTIONS, case_roles
from apps.complaints.models import Draft
from apps.complaints.services import visible_to
from .models import Download, Evidence
from .scanner import MAX_FILE, same_content

SIGNATURES = {".pdf": b"%PDF-", ".png": b"\x89PNG\r\n\x1a\n", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff"}


class UploadInput(serializers.Serializer):
    file = serializers.FileField(max_length=180)


class EvidenceDisplay(serializers.ModelSerializer):
    class Meta:
        model = Evidence
        fields = ("id", "filename", "size", "state", "consumer_visible", "created_at")


def upload_contents(request):
    data = UploadInput(data=request.data)
    data.is_valid(raise_exception=True)
    upload = data.validated_data["file"]
    if upload.size > MAX_FILE:
        raise ValidationError({"file": "The maximum evidence file size is 10 MiB."})
    path = PureWindowsPath(upload.name)
    filename = path.name
    if not filename or any(ord(character) < 32 for character in filename):
        raise ValidationError({"file": "The file name is invalid."})
    content = upload.read(MAX_FILE + 1)
    signature = SIGNATURES.get(path.suffix.lower())
    if not signature or not content.startswith(signature) or len(content) > MAX_FILE:
        raise ValidationError({"file": "Upload a valid PDF, JPEG or PNG file."})
    return filename, content


def store_upload(filename, content, user, consumer_visible, **target):
    record = Evidence(uploader=user, filename=filename, size=len(content),
                      digest=hashlib.sha256(content).hexdigest(), consumer_visible=consumer_visible, **target)
    record.file.save(filename, ContentFile(content), save=False)
    try:
        record.save()
    except Exception:
        record.file.delete(save=False)
        raise
    return record


def accessible(complaint, roles):
    records = complaint.evidence.all()
    if roles & STAFF_ACTIONS.keys():
        return records
    if Role.CONSUMER in roles:
        return records.filter(consumer_visible=True)
    return records.none()


class EvidenceActions:
    @action(detail=True, methods=["get", "post"], parser_classes=[MultiPartParser, FormParser])
    def evidence(self, request, reference=None):
        if request.method == "GET":
            complaint = self.get_object()
            roles = case_roles(request.user, complaint)
            page = self.paginate_queryset(accessible(complaint, roles))
            result = self.get_paginated_response(EvidenceDisplay(page, many=True).data)
            result.data["can_upload"] = bool(roles) and complaint.status not in CLOSED
            return result

        filename, content = upload_contents(request)
        with transaction.atomic():
            complaint = get_object_or_404(visible_to(request.user).select_for_update(), reference=reference)
            roles = case_roles(request.user, complaint)
            if not roles or complaint.status in CLOSED:
                raise PermissionDenied("Evidence upload is unavailable for this complaint.")
            record = store_upload(filename, content, request.user, Role.CONSUMER in roles, complaint=complaint)
        return Response(EvidenceDisplay(record).data, status=201)

    @action(detail=False, methods=["get", "post"], parser_classes=[MultiPartParser, FormParser], url_path="draft-evidence")
    def draft_evidence(self, request):
        if not request.user.grants.filter(role=Role.CONSUMER).exists():
            raise PermissionDenied()
        drafts = Draft.objects.filter(consumer=request.user, complaint__isnull=True)
        if request.method == "GET":
            draft = drafts.first()
            records = draft.evidence.all() if draft else Evidence.objects.none()
            page = self.paginate_queryset(records)
            result = self.get_paginated_response(EvidenceDisplay(page, many=True).data)
            result.data["can_upload"] = bool(draft)
            return result
        filename, content = upload_contents(request)
        with transaction.atomic():
            draft = get_object_or_404(drafts.select_for_update())
            if draft.evidence.count() >= 20:
                raise ValidationError("A draft supports up to 20 evidence uploads.")
            record = store_upload(filename, content, request.user, True, draft=draft)
        return Response(EvidenceDisplay(record).data, status=201)

    @action(detail=False, methods=["post"], url_path=r"draft-evidence/(?P<document_id>[0-9]{1,18})/remove")
    def remove_draft_evidence(self, request, document_id=None):
        if not request.user.grants.filter(role=Role.CONSUMER).exists():
            raise PermissionDenied()
        with transaction.atomic():
            draft = get_object_or_404(Draft.objects.select_for_update(), consumer=request.user, complaint__isnull=True)
            record = get_object_or_404(draft.evidence, pk=document_id)
            document = record.file
            record.delete()
            transaction.on_commit(lambda: document.delete(save=False), robust=True)
        return Response(status=204)

    @action(detail=True, methods=["get"], url_path=r"evidence/(?P<document_id>[0-9]{1,18})/download")
    def evidence_download(self, request, reference=None, document_id=None):
        complaint = self.get_object()
        record = get_object_or_404(accessible(complaint, case_roles(request.user, complaint)),
                                   pk=document_id, state=Evidence.State.CLEAN)
        with record.file.open("rb") as document:
            content = document.read(MAX_FILE + 1)
        if not same_content(record, content):
            Evidence.objects.filter(pk=record.pk).update(state=Evidence.State.BLOCKED)
            raise PermissionDenied("The stored document failed its integrity check.")
        Download.objects.create(evidence=record, actor=request.user)
        response = FileResponse(ContentFile(content), as_attachment=True, filename=record.filename,
                                content_type="application/octet-stream")
        response["X-Content-Type-Options"] = "nosniff"
        return response
