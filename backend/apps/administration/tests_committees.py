from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import AdministratorProfile, Grant, Role


class CommitteeTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(username="committee-admin")
        Grant.objects.create(user=self.admin, role=Role.ADMIN)
        AdministratorProfile.objects.create(user=self.admin, permissions=["complaint_operations"])
        self.member = get_user_model().objects.create_user(username="committee-member@example.com")
        Grant.objects.create(user=self.member, role=Role.ADMIN)
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def test_administrator_can_create_committee_and_add_member(self):
        created = self.client.post("/api/v1/committees/", {"name": "Fictional complaints committee", "active": True}, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        committee_id = created.data["id"]
        joined = self.client.post(f"/api/v1/committees/{committee_id}/members/", {"email": self.member.username}, format="json")
        self.assertEqual(joined.status_code, 204, joined.data)
        members = self.client.get(f"/api/v1/committees/{committee_id}/members/")
        self.assertEqual(members.status_code, 200, members.data)
        self.assertEqual(members.data["results"][0]["user__username"], self.member.username)
