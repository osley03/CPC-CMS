from celery import shared_task
from django.conf import settings

from .models import Evidence
from .scanner import scan


@shared_task(ignore_result=True)
def process_evidence():
    if not settings.CLAMD_HOST:
        return
    for record in Evidence.objects.filter(state=Evidence.State.PENDING).order_by("created_at", "pk")[:25]:
        scan(record)
