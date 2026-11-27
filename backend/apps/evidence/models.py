from uuid import uuid4

from django.conf import settings
from django.core.files.storage import storages
from django.db import models


def private_storage():
    return storages["evidence"]


def evidence_path(instance, filename):
    return f"evidence/{uuid4().hex}"


class Evidence(models.Model):
    class State(models.TextChoices):
        PENDING = "pending", "Awaiting malware scan"
        CLEAN = "clean", "Scan passed"
        BLOCKED = "blocked", "Quarantined"

    complaint = models.ForeignKey("complaints.Complaint", on_delete=models.PROTECT, related_name="evidence", null=True, blank=True)
    draft = models.ForeignKey("complaints.Draft", on_delete=models.PROTECT, related_name="evidence", null=True, blank=True)
    uploader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    file = models.FileField(storage=private_storage, upload_to=evidence_path)
    filename = models.CharField(max_length=180)
    size = models.PositiveIntegerField()
    digest = models.CharField(max_length=64)
    state = models.CharField(max_length=10, choices=State.choices, default=State.PENDING)
    consumer_visible = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    scanned_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        indexes = [models.Index(fields=["state", "created_at"])]
        constraints = [models.CheckConstraint(
            condition=models.Q(complaint__isnull=False, draft__isnull=True) | models.Q(complaint__isnull=True, draft__isnull=False),
            name="evidence_belongs_to_exactly_one_case_or_draft",
        )]


class Download(models.Model):
    evidence = models.ForeignKey(Evidence, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
