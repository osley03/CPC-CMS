from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Grant, Province, Role
from apps.partners.models import Organisation


class RecallTests(TestCase):
    def actor(self, role, province=""):
        actor = get_user_model().objects.create_user(username=role)
        Grant.objects.create(user=actor, role=role, province=province)
        return actor

    def test_recall_requires_approval_and_withholds_internal_risk(self):
        client = APIClient()
        compliance = self.actor(Role.COMPLIANCE, Province.HARARE)
        manager = self.actor(Role.MANAGER, Province.HARARE)
        executive = self.actor(Role.EXECUTIVE)
        supplier = Organisation.objects.create(name="Fictional manufacturer", registry_number="DEMO-1",
            kind=Organisation.Type.SUPPLIER, verified_by=manager, verified_at=timezone.now())
        client.force_authenticate(compliance)
        result = client.post("/api/v1/recalls/", {"product": "Illustrative kettle", "manufacturer": "Fictional",
            "supplier": supplier.pk, "province": Province.HARARE, "batch": "DEMO-A",
            "risk_assessment": "Internal test data", "public_notice": "Fictional recall notice"})
        self.assertEqual(result.status_code, 201, result.data)
        record_id = result.data["id"]
        action = f"/api/v1/recalls/{record_id}/decisions/"
        public = f"/api/v1/recall-alerts/{record_id}/"
        self.assertEqual(client.get(public).status_code, 404)
        self.assertEqual(client.post(action, {"operation": "approve", "details": "Test"}).status_code, 403)
        client.force_authenticate(manager)
        self.assertEqual(client.post(action, {"operation": "approve", "details": "Test approved"}).status_code, 200)
        client.force_authenticate(executive)
        self.assertEqual(client.post(action, {"operation": "publish", "details": "Test published"}).status_code, 200)
        client.force_authenticate(None)
        result = client.get(public)
        self.assertEqual(result.status_code, 200)
        self.assertNotIn("risk_assessment", result.data)
