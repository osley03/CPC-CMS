from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.evidence.models import Evidence
from apps.evidence.scanner import scan


class Command(BaseCommand):
    help = "Process evidence pending malware scanning using the configured ClamAV daemon."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        if not settings.CLAMD_HOST:
            raise CommandError("Set ICPCMS_CLAMD_HOST. Pending documents remain quarantined.")
        limit = options["limit"]
        if not 1 <= limit <= 1000:
            raise CommandError("Limit must be between 1 and 1000.")
        scanned = 0
        pending = 0
        for record in Evidence.objects.filter(state=Evidence.State.PENDING).order_by("created_at", "pk")[:limit]:
            if scan(record):
                scanned += 1
            else:
                pending += 1
        self.stdout.write(f"Processed {scanned} documents. {pending} scans remain pending.")
