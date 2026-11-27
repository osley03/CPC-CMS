from celery import shared_task

from .services import dispatch_due


@shared_task(ignore_result=True)
def deliver_notices():
    dispatch_due()
