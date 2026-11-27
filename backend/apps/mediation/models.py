from uuid import uuid4

from django.conf import settings
from django.db import models


class Mediation(models.Model):
    class Result(models.TextChoices):
        OPEN = "open", "Open"
        AGREED = "agreed", "Settlement agreed"
        UNSUCCESSFUL = "unsuccessful", "Unsuccessful"

    complaint = models.OneToOneField("complaints.Complaint", on_delete=models.PROTECT, related_name="mediation")
    disclosure = models.ForeignKey("partners.Disclosure", on_delete=models.PROTECT)
    officer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    result = models.CharField(max_length=12, choices=Result.choices, default=Result.OPEN)
    outcome_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Session(models.Model):
    mediation = models.ForeignKey(Mediation, on_delete=models.PROTECT, related_name="sessions")
    scheduled_for = models.DateTimeField()
    venue = models.CharField(max_length=220)
    consumer_attended = models.BooleanField(null=True)
    supplier_attended = models.BooleanField(null=True)
    internal_notes = models.TextField(blank=True)
    recorded_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ("-scheduled_for", "-pk")


class Proposal(models.Model):
    class Decision(models.TextChoices):
        ACCEPT = "accept", "Accepted"
        REJECT = "reject", "Rejected"

    mediation = models.ForeignKey(Mediation, on_delete=models.PROTECT, related_name="proposals")
    reference = models.UUIDField(default=uuid4, unique=True, editable=False)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    terms = models.TextField()
    consumer_decision = models.CharField(max_length=8, choices=Decision.choices, blank=True)
    supplier_decision = models.CharField(max_length=8, choices=Decision.choices, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")


class MediationEvent(models.Model):
    mediation = models.ForeignKey(Mediation, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=20)
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
