from datetime import timedelta
from smtplib import SMTPException

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.utils import timezone

from apps.accounts.actions import verified
from apps.accounts.models import ConsumerProfile
from .models import Notice


def record_notice(complaint, recipient, subject):
    """Create an in-app and queued-email notice for non-status operational work."""
    if recipient and recipient.pk != complaint.consumer_id:
        Notice.objects.create(complaint=complaint, recipient=recipient, subject=subject,
                              email_next_attempt=timezone.now())


def record_workflow(event):
    complaint = event.complaint
    reference = str(complaint.reference)
    recipients = {complaint.consumer_id: f"Complaint {reference}: {event.get_after_display().lower()}"}
    if event.after == "assigned" and complaint.officer_id and complaint.officer_id != complaint.consumer_id:
        recipients[complaint.officer_id] = f"Complaint {reference}: assigned"
    for recipient_id, subject in recipients.items():
        Notice.objects.get_or_create(event=event, recipient_id=recipient_id, defaults={
            "complaint": complaint,
            "subject": subject, "email_next_attempt": timezone.now(),
        })


def dispatch_due(limit=25):
    now = timezone.now()
    ids = list(Notice.objects.filter(email_sent_at__isnull=True, email_next_attempt__lte=now)
               .order_by("email_next_attempt", "pk").values_list("pk", flat=True)[:limit])
    for notice_id in ids:
        with transaction.atomic():
            notice = Notice.objects.select_for_update().filter(
                pk=notice_id, email_sent_at__isnull=True, email_next_attempt__lte=now,
            ).first()
            if not notice:
                continue
            recipient = notice.recipient
            notice.email_attempts += 1
            notice.email_next_attempt = None
            opted_out = ConsumerProfile.objects.filter(user=recipient, workflow_email=False).exists()
            if recipient.is_active and not opted_out and verified(recipient):
                try:
                    reference = notice.complaint.reference
                    message = EmailMessage(
                        "ICPCMS complaint update",
                        f"Your complaint reference is {reference}. Keep it for tracking.\n\nSign in to view the update:\n{settings.PUBLIC_APP_URL}/complaints/{reference}",
                        settings.DEFAULT_FROM_EMAIL, [recipient.email],
                    )
                    if message.send() != 1:
                        raise OSError("Email backend did not accept the message.")
                    notice.email_sent_at = timezone.now()
                except (OSError, SMTPException):
                    if notice.email_attempts < 6:
                        notice.email_next_attempt = now + timedelta(minutes=2 ** notice.email_attempts)
            notice.save(update_fields=["email_attempts", "email_sent_at", "email_next_attempt"])
