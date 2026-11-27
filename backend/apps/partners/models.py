from django.conf import settings
from django.db import models

from apps.accounts.models import Province


class Organisation(models.Model):
    class Type(models.TextChoices):
        SUPPLIER = "supplier", "Supplier"
        STAKEHOLDER = "stakeholder", "Stakeholder"

    name = models.CharField(max_length=200)
    kind = models.CharField(choices=Type.choices, max_length=12)
    registry_number = models.CharField(max_length=100)
    industry = models.CharField(max_length=100, blank=True)
    verified_at = models.DateTimeField()
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        ordering = ("name", "pk")
        constraints = [models.UniqueConstraint(fields=["kind", "registry_number"], name="unique_external_registry_number")]


class Membership(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    approved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "organisation"], name="unique_external_member")]


class Disclosure(models.Model):
    complaint = models.ForeignKey("complaints.Complaint", on_delete=models.PROTECT, related_name="disclosures")
    supplier = models.ForeignKey(Organisation, on_delete=models.PROTECT)
    officer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    summary = models.TextField()
    deadline = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        constraints = [models.UniqueConstraint(fields=["complaint", "supplier"], name="one_disclosure_per_supplier_case")]


class Reply(models.Model):
    class Kind(models.TextChoices):
        RESPONSE = "response", "Response"
        SETTLEMENT = "settlement", "Settlement proposal"
        CORRECTIVE_ACTION = "corrective_action", "Corrective action update"

    disclosure = models.ForeignKey(Disclosure, on_delete=models.PROTECT, related_name="replies")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")


class StakeholderRecord(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending verification"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    province = models.CharField(max_length=24, choices=Province.choices)
    external_reference = models.CharField(max_length=120)
    category = models.CharField(max_length=100)
    supplier = models.CharField(max_length=180)
    description = models.TextField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    response = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(null=True)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        constraints = [
            models.UniqueConstraint(fields=["organisation", "external_reference"], name="unique_stakeholder_record_reference"),
        ]

class ImportBatch(models.Model):
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    digest = models.CharField(max_length=64)
    total = models.PositiveSmallIntegerField()
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organisation", "digest"], name="one_identical_batch_per_organisation"),
        ]
