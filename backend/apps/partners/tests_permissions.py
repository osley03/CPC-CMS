from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import AdministratorProfile, Grant, Role


class RegistryPermissionTests(TestCase):
    def test_registry_permission_controls_supplier_creation(self):
        user = get_user_model().objects.create_user(username="registry-administrator")
        Grant.objects.create(user=user, role=Role.ADMIN)
        AdministratorProfile.objects.create(user=user, permissions=["registry"])
        client = APIClient(); client.force_authenticate(user)
        created = client.post("/api/v1/organisations/", {
            "name": "Fictional supplier", "kind": "supplier", "registry_number": "REG-001", "industry": "Retail",
        }, format="json")
        self.assertEqual(created.status_code, 201, created.data)

        user.administrator_profile.permissions = ["content"]
        user.administrator_profile.save(update_fields=["permissions"])
        denied = client.post("/api/v1/organisations/", {
            "name": "Other supplier", "kind": "supplier", "registry_number": "REG-002", "industry": "Retail",
        }, format="json")
        self.assertEqual(denied.status_code, 403)
