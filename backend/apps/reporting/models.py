from django.conf import settings
from django.db import models


class ReportAccess(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    report_key = models.CharField(max_length=40)
    parameters = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
