from celery import shared_task

from .escalations import escalate_overdue_tasks


@shared_task(ignore_result=True)
def scan_overdue_tasks():
    escalate_overdue_tasks()
