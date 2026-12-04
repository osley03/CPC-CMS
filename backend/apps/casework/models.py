from django.conf import settings
from django.db import models


class Entry(models.Model):
    class TaskStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        IN_PROGRESS = "in_progress", "In progress"
        BLOCKED = "blocked", "Blocked"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    class TaskPriority(models.TextChoices):
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"
    class Kind(models.TextChoices):
        MESSAGE = "message", "Message"
        REQUEST = "information_request", "Information request"
        RESPONSE = "information_response", "Information response"
        INVESTIGATION = "investigation", "Investigation activity"
        SUPPLIER = "supplier_response", "Supplier response"
        MEDIATION = "mediation", "Mediation record"
        REFERRAL = "referral", "Referral"
        ESCALATION = "escalation", "Escalation"
        APPOINTMENT = "appointment", "Appointment"
        TASK = "task", "Internal task"
        REMEDY = "remedy_confirmation", "Consumer remedy confirmation"
        REVIEW = "review_request", "Review request"
        REOPEN = "reopening_request", "Reopening request"

    complaint = models.ForeignKey("complaints.Complaint", on_delete=models.PROTECT, related_name="casework")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=24, choices=Kind.choices)
    subject = models.CharField(max_length=180)
    body = models.TextField()
    destination = models.CharField(max_length=180, blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    end_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
                                    related_name="assigned_casework")
    task_status = models.CharField(max_length=16, choices=TaskStatus.choices, default=TaskStatus.PENDING)
    priority = models.CharField(max_length=10, choices=TaskPriority.choices, default=TaskPriority.NORMAL)
    completion_note = models.TextField(blank=True)
    reply_to = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="replies")
    consumer_visible = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        indexes = [models.Index(fields=["complaint", "kind", "-created_at"])]
        constraints = [
            models.UniqueConstraint(fields=["reply_to"], condition=models.Q(kind="information_response"),
                                    name="one_response_per_information_request"),
            models.UniqueConstraint(fields=["complaint"], condition=models.Q(kind="remedy_confirmation"),
                                    name="one_consumer_confirmation_per_complaint"),
        ]


class Receipt(models.Model):
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name="receipts")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["entry", "user"], name="one_read_receipt_per_recipient")]


class Survey(models.Model):
    complaint = models.OneToOneField("complaints.Complaint", on_delete=models.PROTECT, related_name="survey")
    consumer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    overall = models.PositiveSmallIntegerField()
    communication = models.PositiveSmallIntegerField()
    resolution = models.PositiveSmallIntegerField()
    comments = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(
            condition=models.Q(overall__range=(1, 5), communication__range=(1, 5), resolution__range=(1, 5)),
            name="survey_ratings_between_one_and_five",
        )]

class Remedy(models.Model):
    class Kind(models.TextChoices):
        REFUND = "refund", "Refund"
        COMPENSATION = "compensation", "Compensation"
        REPAIR = "repair", "Repair"
        REPLACEMENT = "replacement", "Replacement"
        CORRECTIVE = "corrective", "Corrective action"
        OTHER = "other", "Other remedy"

    class State(models.TextChoices):
        PROPOSED = "proposed", "Proposed"
        AGREED = "agreed", "Agreed"
        PARTIAL = "partial", "Partially verified"
        NONCOMPLIANT = "noncompliant", "Non-compliant"
        VERIFIED = "verified", "Verified"
        ARCHIVED = "archived", "Archived after reopening"

    complaint = models.ForeignKey("complaints.Complaint", on_delete=models.PROTECT, related_name="remedies")
    proposed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    description = models.TextField()
    amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, blank=True, choices=[("USD", "USD"), ("ZWG", "ZWG"), ("ZAR", "ZAR")])
    deadline = models.DateField()
    state = models.CharField(max_length=16, choices=State.choices, default=State.PROPOSED)
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        constraints = [models.CheckConstraint(condition=models.Q(amount__isnull=True) | models.Q(amount__gt=0),
                                               name="positive_remedy_amount")]


class RemedyCheck(models.Model):
    class Finding(models.TextChoices):
        PARTIAL = "partial", "Partially verified"
        NONCOMPLIANT = "noncompliant", "Non-compliant"
        VERIFIED = "verified", "Verified"

    remedy = models.ForeignKey(Remedy, on_delete=models.PROTECT)
    officer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    finding = models.CharField(max_length=16, choices=Finding.choices)
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

class ScheduleEvent(models.Model):
    class Operation(models.TextChoices):
        RESCHEDULE = "reschedule", "Reschedule"
        CANCEL = "cancel", "Cancel"
        COMPLETE = "complete", "Complete"

    entry = models.ForeignKey(Entry, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    operation = models.CharField(max_length=12, choices=Operation.choices)
    reason = models.TextField()
    previous_due_at = models.DateTimeField(null=True)
    current_due_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

class Assessment(models.Model):
    complaint = models.ForeignKey("complaints.Complaint", on_delete=models.PROTECT, related_name="assessments")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    jurisdiction = models.CharField(max_length=16, choices=[
        ("in_scope", "Within scope"), ("out_of_scope", "Outside scope"), ("uncertain", "Requires review"),
    ])
    eligibility = models.CharField(max_length=12, choices=[
        ("eligible", "Eligible"), ("ineligible", "Ineligible"), ("pending", "Pending review"),
    ])
    risk = models.CharField(max_length=10, choices=[
        ("routine", "Routine"), ("elevated", "Elevated"), ("urgent", "Urgent"),
    ])
    rationale = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")

class TaskEscalation(models.Model):
    task = models.OneToOneField(Entry, on_delete=models.PROTECT, related_name="task_escalation")
    due_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    resolution = models.TextField(blank=True)

    class Meta:
        ordering = ("-created_at", "-pk")

class Investigation(models.Model):
    class State(models.TextChoices):
        DRAFT = "draft", "In progress"
        SUBMITTED = "submitted", "Awaiting review"
        APPROVED = "approved", "Approved"

    complaint = models.OneToOneField("complaints.Complaint", on_delete=models.PROTECT)
    plan = models.TextField()
    findings = models.TextField(blank=True)
    state = models.CharField(max_length=12, choices=State.choices, default=State.DRAFT)


class InvestigationEvent(models.Model):
    class Operation(models.TextChoices):
        PLAN = "plan", "Plan"
        INSPECTION = "inspection", "Inspection"
        INTERVIEW = "interview", "Interview"
        SUBMIT = "submit", "Submit findings"
        APPROVE = "approve", "Approve findings"
        RETURN = "return", "Return findings"

    investigation = models.ForeignKey(Investigation, on_delete=models.PROTECT, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    operation = models.CharField(max_length=12, choices=Operation.choices)
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")
