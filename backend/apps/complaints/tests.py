from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import Grant, Province, Role
from .models import Status, WorkflowEvent


class ComplaintWorkflowTests(TestCase):
    def actor(self, role, suffix="", province=Province.HARARE):
        user = get_user_model().objects.create_user(username=role.value + suffix)
        Grant.objects.create(user=user, role=role, province=province)
        return user

    def setUp(self):
        self.client = APIClient()
        self.consumer = self.actor(Role.CONSUMER, province="")
        self.client.force_authenticate(self.consumer)
        response = self.client.post("/api/v1/complaints/", {
            "subject": "Faulty lamp", "supplier": "Example shop", "province": Province.HARARE,
            "description": "The lamp does not work.", "requested_remedy": "Refund",
        })
        self.assertEqual(response.status_code, 201)
        self.reference = response.data["reference"]
        self.detail = f"/api/v1/complaints/{self.reference}/"

    def test_scope_and_confidential_workflow_notes(self):
        for viewer in [
            self.actor(Role.CONSUMER, "other", ""), self.actor(Role.INTAKE, province=Province.MIDLANDS),
            self.actor(Role.OFFICER),
        ]:
            self.client.force_authenticate(viewer)
            self.assertEqual(self.client.get(self.detail).status_code, 404)
            self.assertEqual(self.client.get("/api/v1/complaints/metrics/").data["total"], 0)
        # Administrators are the authorised institutional portal in the
        # consolidated two-role system.
        self.client.force_authenticate(self.actor(Role.ADMIN))
        self.assertEqual(self.client.get(self.detail).status_code, 200)
        self.client.force_authenticate(self.consumer)
        self.assertEqual(self.client.get(self.detail).status_code, 200)
        response = self.client.post(self.detail + "advance/", {"target": Status.REJECTED, "note": "Reason"})
        self.assertEqual(response.status_code, 400)

    def test_workflow_requires_approval_and_verified_remedy(self):
        intake = self.actor(Role.ADMIN, "intake")
        supervisor = self.actor(Role.ADMIN, "supervisor")
        officer = self.actor(Role.ADMIN, "officer")
        compliance = self.actor(Role.ADMIN, "compliance")
        self.client.force_authenticate(intake)
        self.assertEqual(self.client.post(self.detail + "advance/", {"target": Status.REJECTED}).status_code, 400)
        for actor, target, extra in [
            (intake, Status.ACCEPTED, {}),
            (supervisor, Status.ASSIGNED, {"officer": officer.pk}),
            (officer, Status.INVESTIGATING, {}),
            (officer, Status.PROPOSED, {"note": "Private proposal"}),
            (supervisor, Status.APPROVED, {}),
            (compliance, Status.VERIFIED, {"note": "Private proof"}),
            (supervisor, Status.CLOSED, {"note": "Outcome recorded"}),
        ]:
            self.client.force_authenticate(actor)
            response = self.client.post(self.detail + "advance/", {"target": target, **extra})
            self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(WorkflowEvent.objects.filter(complaint__reference=self.reference).count(), 8)
        self.client.force_authenticate(self.consumer)
        result = self.client.get(self.detail)
        self.assertEqual(result.data["status"], Status.CLOSED)
        self.assertEqual(len(result.data["timeline"]), 8)
        self.assertNotIn("Private proposal", str(result.data))

    def test_reference_filter(self):
        result = self.client.get("/api/v1/complaints/", {"reference": self.reference})
        self.assertEqual(result.data["count"], 1)

    def test_anonymous_requests_cannot_login_without_csrf(self):
        browser = APIClient(enforce_csrf_checks=True)
        response = browser.post("/api/v1/login/", {"email": "test@example.com", "password": "sample"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_draft_persistence_validation_submission_retry_and_isolation(self):
        path = "/api/v1/complaints/draft/"
        submission = "/api/v1/complaints/submit-draft/"
        first = self.client.post(path, {"subject": "Saved draft"}, format="json")
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(self.client.get(path).data["values"]["subject"], "Saved draft")
        self.assertEqual(self.client.post(submission, {"id": first.data["id"]}).status_code, 400)
        completed = self.client.post(path, {
            "subject": "Saved draft", "supplier": "Fictional supplier", "description": "Faulty appliance",
            "province": Province.HARARE, "category": "Product quality", "requested_remedy": "Repair",
            "contact_email": "fictional@example.com", "preferred_contact": "email", "contacted_supplier": False,
            "remedy_type": "repair", "privacy_acknowledged": True, "accuracy_declared": True,
            "amount": "14.99", "currency": "USD",
        }, format="json")
        self.assertEqual(completed.status_code, 200, completed.data)
        self.assertEqual(completed.data["id"], first.data["id"])
        result = self.client.post(submission, {"id": first.data["id"]})
        self.assertEqual(result.status_code, 201, result.data)
        repeated = self.client.post(submission, {"id": first.data["id"]})
        self.assertEqual(repeated.data["reference"], result.data["reference"])
        self.client.force_authenticate(self.actor(Role.CONSUMER, "draft-other", ""))
        self.assertEqual(self.client.post(submission, {"id": first.data["id"]}).status_code, 404)


# Keep focused complaint tests discoverable through the ordinary Django test
# command as well as their individual module labels.
from .tests_conflicts import *  # noqa: F401,F403,E402
from .tests_deadlines import *  # noqa: F401,F403,E402
from .tests_exports import *  # noqa: F401,F403,E402
