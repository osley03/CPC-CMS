import uuid

from django.conf import settings
from django.db import models

from apps.accounts.models import Province


class Status(models.TextChoices):
    SUBMITTED = "submitted", "Submitted"
    ACCEPTED = "accepted", "Accepted"
    REJECTED = "rejected", "Rejected"
    ASSIGNED = "assigned", "Assigned"
    INVESTIGATING = "investigating", "Investigating"
    PROPOSED = "proposed", "Resolution proposed"
    APPROVED = "approved", "Remedy approved"
    VERIFIED = "verified", "Remedy verified"
    CLOSED = "closed", "Closed"


class Complaint(models.Model):
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    consumer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="complaints")
    officer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="assignments", null=True)
    province = models.CharField(max_length=24, choices=Province.choices)
    supplier = models.CharField(max_length=200)
    subject = models.CharField(max_length=200)
    description = models.TextField()
    requested_remedy = models.TextField()
    submission_details = models.JSONField(default=dict, blank=True)
    source = models.CharField(max_length=10, default="web", choices=[
        ("web", "Web"), ("walk_in", "Walk-in"), ("telephone", "Telephone"), ("email", "Email"),
    ])
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.SUBMITTED)
    due_at = models.DateField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["province", "status", "-created_at"])]


class WorkflowEvent(models.Model):
    complaint = models.ForeignKey(Complaint, on_delete=models.PROTECT, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    before = models.CharField(max_length=24, blank=True)
    after = models.CharField(max_length=24, choices=Status.choices)
    note = models.TextField(blank=True)
    public_summary = models.TextField(blank=True)
    officer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]

class Draft(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    consumer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    complaint = models.OneToOneField(Complaint, on_delete=models.PROTECT, null=True, blank=True, related_name="source_draft")
    values = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["consumer"], condition=models.Q(complaint__isnull=True),
                                    name="one_active_complaint_draft"),
        ]

class SpecialistAssignment(models.Model):
    complaint = models.ForeignKey(Complaint, on_delete=models.PROTECT, related_name="specialists")
    role = models.CharField(max_length=24)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    assigned_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["complaint", "role"], name="one_specialist_per_case_role")]


class CaseControlEvent(models.Model):
    class Operation(models.TextChoices):
        REASSIGN = "reassign", "Reassign officer"
        SPECIALIST = "specialist", "Assign specialist"
        TRANSFER = "transfer", "Transfer province"
        REOPEN = "reopen", "Reopen a case"

    complaint = models.ForeignKey(Complaint, on_delete=models.PROTECT, related_name="control_events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    operation = models.CharField(max_length=12, choices=Operation.choices)
    reason = models.TextField()
    changes = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")


class ConflictDeclaration(models.Model):
    complaint = models.ForeignKey(Complaint, on_delete=models.PROTECT, related_name="conflicts")
    administrator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    details = models.TextField()
    recused_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        constraints = [models.UniqueConstraint(fields=["complaint", "administrator"], name="one_conflict_declaration_per_administrator")]

class AcknowledgementDownload(models.Model):
    complaint = models.ForeignKey(Complaint, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)


class ComplaintSummaryDownload(models.Model):
    """Audit trail for controlled administrator case-summary documents."""
    complaint = models.ForeignKey(Complaint, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)


class ApprovalRequest(models.Model):
    class Kind(models.TextChoices):
        RESOLUTION = "resolution", "Resolution decision"
        SENSITIVE = "sensitive", "Sensitive handling"
        CLOSURE = "closure", "Complaint closure"

    class State(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    complaint = models.ForeignKey(Complaint, on_delete=models.PROTECT, related_name="approval_requests")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requested_approvals")
    reason = models.TextField()
    state = models.CharField(max_length=12, choices=State.choices, default=State.PENDING)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="decided_approvals")
    decision_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        constraints = [models.UniqueConstraint(fields=["complaint", "kind"], condition=models.Q(state="pending"), name="one_pending_approval_per_kind")]
