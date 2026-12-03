from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.casework.services import case_roles
from apps.complaints.services import submit

from .models import AdministratorProfile, Grant, Province, Role


class AdministratorPermissionProfileTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="restricted-administrator")
        Grant.objects.create(user=self.user, role=Role.ADMIN)
        AdministratorProfile.objects.create(user=self.user, permissions=["complaint_operations"])
        self.consumer = get_user_model().objects.create_user(username="consumer-for-permissions")
        Grant.objects.create(user=self.consumer, role=Role.CONSUMER)
        self.complaint = submit(self.consumer, {
            "province": Province.HARARE, "supplier": "Fictional supplier", "subject": "Permission test",
            "description": "Fictional complaint", "requested_remedy": "Fictional remedy",
        })
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_case_access_is_limited_to_assigned_capabilities(self):
        roles = case_roles(self.user, self.complaint)
        self.assertIn(Role.OFFICER, roles)
        self.assertNotIn(Role.INVESTIGATOR, roles)
        self.assertNotIn(Role.MEDIATOR, roles)
        self.assertNotIn(Role.LEGAL, roles)
        self.assertNotIn(Role.COMPLIANCE, roles)

    def test_restricted_administrator_cannot_open_reporting_or_configuration(self):
        self.assertEqual(self.client.get("/api/v1/reports/operations/").status_code, 403)
        self.assertEqual(self.client.get("/api/v1/settings/accounts/").status_code, 403)

    def test_configuration_administrator_can_suspend_another_administrator(self):
        controller = get_user_model().objects.create_user(username="configuration-administrator")
        Grant.objects.create(user=controller, role=Role.ADMIN)
        AdministratorProfile.objects.create(user=controller, permissions=["configuration"])
        self.client.force_authenticate(controller)
        result = self.client.post(f"/api/v1/settings/accounts/{self.user.pk}/activation/", {
            "active": False, "reason": "Fictional access review",
        }, format="json")
        self.assertEqual(result.status_code, 200, result.data)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertFalse(self.user.has_usable_password())
