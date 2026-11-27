from django.core.management.base import BaseCommand

from apps.casework.escalations import escalate_overdue_tasks


class Command(BaseCommand):
    help = "Scan eligible overdue complaint tasks and record one escalation per task."

    def handle(self, *args, **options):
        escalate_overdue_tasks()
        self.stdout.write(self.style.SUCCESS("Overdue-task scan completed."))
