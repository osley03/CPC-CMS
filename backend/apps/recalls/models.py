from django.conf import settings
from django.db import models

from apps.accounts.models import Province


class Recall(models.Model):
    class Status(models.TextChoices):
        PROPOSED = "proposed", "Proposed"
        APPROVED = "approved", "Approved"
        PUBLISHED = "published", "Published"
        CLOSED = "closed", "Closed"

    product = models.CharField(max_length=220)
    manufacturer = models.CharField(max_length=220)
    supplier = models.ForeignKey("partners.Organisation", on_delete=models.PROTECT)
    province = models.CharField(max_length=24, choices=Province.choices)
    batch = models.CharField(max_length=180)
    risk_assessment = models.TextField()
    public_notice = models.TextField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PROPOSED)
    proposer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    published_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")


class RecallEvent(models.Model):
    recall = models.ForeignKey(Recall, on_delete=models.PROTECT, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    operation = models.CharField(max_length=12)
    details = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")
