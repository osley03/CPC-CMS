import hashlib
import socket
import struct

from django.conf import settings
from django.utils import timezone

from .models import Evidence

MAX_FILE = 10 * 1024 * 1024


def same_content(record, content):
    return len(content) == record.size and hashlib.sha256(content).hexdigest() == record.digest


def clamd_result(content):
    if not settings.CLAMD_HOST:
        return None
    try:
        with socket.create_connection((settings.CLAMD_HOST, settings.CLAMD_PORT), timeout=3) as scanner:
            scanner.sendall(b"zINSTREAM\0")
            for offset in range(0, len(content), 65536):
                chunk = content[offset:offset + 65536]
                scanner.sendall(struct.pack("!I", len(chunk)) + chunk)
            scanner.sendall(b"\0" * 4)
            reply = bytearray()
            while b"\0" not in reply and len(reply) < 1024:
                chunk = scanner.recv(1024 - len(reply))
                if not chunk:
                    return None
                reply.extend(chunk)
    except OSError:
        return None
    result, separator, _ = reply.partition(b"\0")
    if not separator:
        return None
    if result == b"stream: OK":
        return Evidence.State.CLEAN
    if result.startswith(b"stream: ") and result.endswith(b" FOUND"):
        return Evidence.State.BLOCKED
    return None


def scan(record):
    try:
        with record.file.open("rb") as document:
            content = document.read(MAX_FILE + 1)
    except FileNotFoundError:
        return None
    result = clamd_result(content) if same_content(record, content) else Evidence.State.BLOCKED
    if result:
        Evidence.objects.filter(pk=record.pk, state=Evidence.State.PENDING).update(state=result, scanned_at=timezone.now())
    return result
