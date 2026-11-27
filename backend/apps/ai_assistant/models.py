from django.conf import settings
from django.db import models


class Suggestion(models.Model):
    class Mode(models.TextChoices):
        SUMMARY = "summary", "Summarise"
        CATEGORY = "category", "Suggest a category"
        ROUTING = "routing", "Suggest routing"
        RESPONSE = "response", "Draft a response"
        INVESTIGATION = "investigation", "Draft an investigation summary"
        TRANSLATION = "translation", "Translate between English, Shona and Ndebele"
        URGENCY = "urgency", "Identify potential urgency signals"

    complaint = models.ForeignKey("complaints.Complaint", on_delete=models.PROTECT, related_name="suggestions")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requested_suggestions")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="reviewed_suggestions")
    mode = models.CharField(max_length=16, choices=Mode.choices)
    model_name = models.CharField(max_length=120)
    approval_identifier = models.CharField(max_length=100)
    result = models.TextField()
    decision = models.CharField(max_length=12, choices=[("accepted", "Accepted for reference"), ("discarded", "Discarded")], blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ("-created_at", "-pk")
