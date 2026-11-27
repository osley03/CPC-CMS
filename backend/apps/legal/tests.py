from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import Grant, Province, Role
from apps.complaints.models import SpecialistAssignment
from apps.complaints.services import submit
from .models import NoticeTemplate


class LegalTests(TestCase):
    def actor(self, role, province=""):
        user = get_user_model().objects.create_user(username=role)
        Grant.objects.create(user=user, role=role, province=province)
        return user

    def test_legal_notice_needs_separate_approval_and_is_confidential(self):
        consumer = self.actor(Role.CONSUMER)
        counsel = self.actor(Role.LEGAL, Province.HARARE)
        supervisor = self.actor(Role.SUPERVISOR, Province.HARARE)
        admin = self.actor(Role.SUPER_ADMIN)
        complaint = submit(consumer, {"supplier": "Fictional Supplier", "subject": "Fictional complaint",
            "description": "Test details", "province": Province.HARARE, "requested_remedy": "Refund"})
        SpecialistAssignment.objects.create(complaint=complaint, role=Role.LEGAL, user=counsel)
        template = NoticeTemplate.objects.create(name="Fictional approved notice template", version=1,
            preamble="Instructions for fictional test", approved_by=admin)
        client = APIClient()
        endpoint = f"/api/v1/complaints/{complaint.reference}/legal-notices/"
        client.force_authenticate(counsel)
        result = client.post(endpoint, {"template": template.pk, "recipient": "Fictional Recipient",
            "subject": "Fictional notice", "body": "Fictional notice text"})
        self.assertEqual(result.status_code, 201, result.data)
        notice = endpoint + str(result.data["id"]) + "/"
        self.assertEqual(client.get(notice + "download/").status_code, 404)
        self.assertEqual(client.post(notice + "decision/", {"operation": "approve", "reason": "Test"}).status_code, 403)
        client.force_authenticate(supervisor)
        self.assertEqual(client.post(notice + "decision/", {"operation": "approve", "reason": "Test"}).status_code, 200)
        client.force_authenticate(counsel)
        self.assertEqual(client.post(notice + "decision/", {"operation": "issue", "reason": "Test delivery"}).status_code, 200)
        pdf = client.get(notice + "download/")
        self.assertTrue(b"".join(pdf.streaming_content).startswith(b"%PDF-"))
        client.force_authenticate(consumer)
        self.assertEqual(client.get(notice + "download/").status_code, 403)
