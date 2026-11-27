from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import Grant, Province, Role
from apps.complaints.services import submit
from .models import Download, Evidence
from .scanner import scan


class EvidenceTests(TestCase):
    def test_upload_quarantine_download_and_scope(self):
        with TemporaryDirectory() as directory, patch.object(
            Evidence._meta.get_field("file"), "storage", FileSystemStorage(location=directory)
        ):
            user_model = get_user_model()
            consumer = user_model.objects.create_user(username="evidence-owner")
            other = user_model.objects.create_user(username="other-consumer")
            for user in (consumer, other):
                Grant.objects.create(user=user, role=Role.CONSUMER)
            complaint = submit(consumer, {"subject": "Fictional case", "supplier": "Fictional supplier",
                                         "province": Province.HARARE, "description": "Sample", "requested_remedy": "Refund"})
            endpoint = f"/api/v1/complaints/{complaint.reference}/evidence/"
            client = APIClient()
            client.force_authenticate(consumer)
            invalid = client.post(endpoint, {"file": SimpleUploadedFile("invalid.pdf", b"not a PDF")})
            self.assertEqual(invalid.status_code, 400)
            content = b"%PDF-1.7\nFictional test bytes"
            result = client.post(endpoint, {"file": SimpleUploadedFile("receipt.pdf", content)})
            self.assertEqual(result.status_code, 201, result.data)
            self.assertEqual(result.data["state"], Evidence.State.PENDING)
            record = Evidence.objects.get(pk=result.data["id"])
            download = endpoint + str(record.pk) + "/download/"
            self.assertEqual(client.get(download).status_code, 404)
            with patch("apps.evidence.scanner.clamd_result", return_value=Evidence.State.CLEAN):
                scan(record)
            client.force_authenticate(other)
            self.assertEqual(client.get(download).status_code, 404)
            client.force_authenticate(consumer)
            response = client.get(download)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(b"".join(response.streaming_content), content)
            self.assertEqual(Download.objects.filter(evidence=record, actor=consumer).count(), 1)
