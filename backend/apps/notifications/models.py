from django.conf import settings
from django.db import models


class Notice(models.Model):
    event = models.ForeignKey("complaints.WorkflowEvent", on_delete=models.PROTECT, null=True, blank=True)
    complaint = models.ForeignKey("complaints.Complaint", on_delete=models.PROTECT, null=True, blank=True)
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    subject = models.CharField(max_length=180)
    read_at = models.DateTimeField(null=True)
    email_sent_at = models.DateTimeField(null=True)
    email_attempts = models.PositiveSmallIntegerField(default=0)
    email_next_attempt = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        constraints = [
            models.UniqueConstraint(fields=["event", "recipient"], name="one_notification_per_event_recipient"),
        ]
        indexes = [models.Index(fields=["recipient", "read_at"]), models.Index(fields=["email_next_attempt"])]
