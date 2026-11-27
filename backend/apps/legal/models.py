from uuid import uuid4

from django.conf import settings
from django.db import models


class LegalRecord(models.Model):
    class Kind(models.TextChoices):
        ASSESSMENT = "assessment", "Legal assessment"
        CORRESPONDENCE = "correspondence", "Legal correspondence"
        COURT = "court", "Court referral"
        REGULATOR = "regulator", "Regulatory referral"
        OUTCOME = "outcome", "Legal outcome"

    complaint = models.ForeignKey("complaints.Complaint", on_delete=models.PROTECT, related_name="legal_records")
    officer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    subject = models.CharField(max_length=180)
    details = models.TextField()
    provisions = models.CharField(max_length=500, blank=True)
    destination = models.CharField(max_length=180, blank=True)
    deadline = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")


class NoticeTemplate(models.Model):
    name = models.CharField(max_length=160)
    version = models.PositiveSmallIntegerField()
    preamble = models.TextField()
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    approved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("name", "-version")
        constraints = [models.UniqueConstraint(fields=["name", "version"], name="unique_notice_template_version")]


class LegalNotice(models.Model):
    class Status(models.TextChoices):
        DRAFTED = "drafted", "Awaiting approval"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        ISSUED = "issued", "Issuance recorded"

    complaint = models.ForeignKey("complaints.Complaint", on_delete=models.PROTECT, related_name="legal_notices")
    reference = models.UUIDField(default=uuid4, unique=True, editable=False)
    template = models.ForeignKey(NoticeTemplate, on_delete=models.PROTECT)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recipient = models.CharField(max_length=220)
    subject = models.CharField(max_length=180)
    body = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFTED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")


class NoticeEvent(models.Model):
    notice = models.ForeignKey(LegalNotice, on_delete=models.PROTECT, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    operation = models.CharField(max_length=12)
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")
