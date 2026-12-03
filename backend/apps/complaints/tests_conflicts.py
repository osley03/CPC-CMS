from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import AdministratorProfile, Grant, Province, Role
from apps.casework.services import case_roles
from .services import submit


class ConflictDeclarationTests(TestCase):
    def setUp(self):
        self.consumer = get_user_model().objects.create_user(username="conflict-consumer")
        Grant.objects.create(user=self.consumer, role=Role.CONSUMER)
        self.admin = get_user_model().objects.create_user(username="conflicted-administrator")
        Grant.objects.create(user=self.admin, role=Role.ADMIN)
        AdministratorProfile.objects.create(user=self.admin, permissions=["complaint_operations"])
        self.complaint = submit(self.consumer, {"province": Province.HARARE, "supplier": "Fictional supplier", "subject": "Conflict test", "description": "Details", "requested_remedy": "Remedy"})
        self.client = APIClient(); self.client.force_authenticate(self.admin)

    def test_recusal_removes_case_access_and_workflow_actions(self):
        endpoint = f"/api/v1/complaints/{self.complaint.reference}/conflicts/"
        result = self.client.post(endpoint, {"details": "Fictional prior relationship", "recuse": True}, format="json")
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(case_roles(self.admin, self.complaint), set())
        result = self.client.post(f"/api/v1/complaints/{self.complaint.reference}/advance/", {"target": "accepted"}, format="json")
        self.assertEqual(result.status_code, 400, result.data)
