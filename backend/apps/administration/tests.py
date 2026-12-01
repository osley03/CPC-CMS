from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import Grant, Province, Role


class AccountAccessTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.super_admin = users.create_user(username="super-admin@example.com", password="Strong-password-!123")
        Grant.objects.create(user=self.super_admin, role=Role.SUPER_ADMIN)
        self.member = users.create_user(username="staff@example.com", password="Strong-password-!123")
        Grant.objects.create(user=self.member, role=Role.CONSUMER)
        self.client = APIClient()
        self.client.force_authenticate(self.super_admin)

    def test_super_admin_can_assign_a_provincial_staff_role(self):
        response = self.client.post(
            f"/api/v1/settings/accounts/{self.member.pk}/access/",
            {"role": Role.OFFICER, "province": Province.HARARE},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(list(self.member.grants.values_list("role", "province")), [(Role.OFFICER, Province.HARARE)])

    def test_provincial_role_requires_a_province(self):
        response = self.client.post(
            f"/api/v1/settings/accounts/{self.member.pk}/access/",
            {"role": Role.OFFICER, "province": ""},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
