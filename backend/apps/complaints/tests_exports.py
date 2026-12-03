from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import AdministratorProfile, Grant, Province, Role
from .services import submit


class ComplaintExportTests(TestCase):
    def test_authorised_administrator_can_export_filtered_complaints(self):
        consumer = get_user_model().objects.create_user(username="export-consumer")
        Grant.objects.create(user=consumer, role=Role.CONSUMER)
        complaint = submit(consumer, {"province": Province.HARARE, "supplier": "Fictional supplier", "subject": "Exportable complaint", "description": "Details", "requested_remedy": "Remedy"})
        administrator = get_user_model().objects.create_user(username="export-administrator")
        Grant.objects.create(user=administrator, role=Role.ADMIN)
        AdministratorProfile.objects.create(user=administrator, permissions=["complaint_operations"])
        client = APIClient(); client.force_authenticate(administrator)
        response = client.get("/api/v1/complaints/export/?search=Exportable")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        self.assertIn(str(complaint.reference), response.content.decode())
