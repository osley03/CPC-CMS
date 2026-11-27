from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Grant, Province, Role
from apps.complaints.services import submit
from .models import Membership, Organisation


class OrganisationTests(TestCase):
    def create_actor(self, name, role, province=""):
        actor = get_user_model().objects.create_user(username=name)
        Grant.objects.create(user=actor, role=role, province=province)
        return actor

    def setUp(self):
        self.client = APIClient()
        self.admin = self.create_actor("admin", Role.ADMIN)
        self.consumer = self.create_actor("consumer", Role.CONSUMER)
        self.supervisor = self.create_actor("supervisor", Role.SUPERVISOR, Province.HARARE)
        self.supplier = self.create_actor("supplier", Role.SUPPLIER)
        self.unapproved = self.create_actor("unapproved", Role.SUPPLIER)
        self.company = Organisation.objects.create(name="Fictional Supplier", kind=Organisation.Type.SUPPLIER,
            registry_number="FICTIONAL-S", verified_at=timezone.now(), verified_by=self.admin)
        Membership.objects.create(user=self.supplier, organisation=self.company, approved_by=self.admin)

    def test_disclosure_excludes_private_complaint_data_and_unapproved_users(self):
        complaint = submit(self.consumer, {"supplier": "Fictional supplier", "subject": "Private subject",
            "description": "Confidential complaint text", "requested_remedy": "Repair", "province": Province.HARARE})
        case = f"/api/v1/complaints/{complaint.reference}/"
        self.client.force_authenticate(self.supervisor)
        result = self.client.post(case + "disclosures/", {
            "supplier": self.company.pk, "summary": "Approved supplier disclosure",
            "deadline": "2027-01-15",
        })
        self.assertEqual(result.status_code, 201, result.data)
        endpoint = f"/api/v1/supplier-disclosures/{result.data['id']}/"
        self.client.force_authenticate(self.unapproved)
        self.assertEqual(self.client.get(endpoint).status_code, 404)
        self.client.force_authenticate(self.supplier)
        view = self.client.get(endpoint)
        self.assertEqual(view.status_code, 200)
        self.assertNotIn("Confidential complaint text", str(view.data))
        self.assertEqual(self.client.get(case).status_code, 404)
        self.assertEqual(self.client.post(endpoint + "responses/", {"kind": "response", "body": "Supplier reply"}).status_code, 201)
        self.client.force_authenticate(self.supervisor)
        responses = self.client.get(case + f"disclosures/{view.data['id']}/responses/")
        self.assertEqual(responses.data["results"][0]["body"], "Supplier reply")

    def test_stakeholder_review_uses_province(self):
        author = self.create_actor("stakeholder", Role.STAKEHOLDER)
        organisation = Organisation.objects.create(name="Fictional stakeholder", kind=Organisation.Type.STAKEHOLDER,
            registry_number="FICTIONAL-O", verified_at=timezone.now(), verified_by=self.admin)
        Membership.objects.create(user=author, organisation=organisation, approved_by=self.admin)
        self.client.force_authenticate(author)
        result = self.client.post("/api/v1/stakeholder-records/", {
            "organisation": organisation.pk, "province": Province.HARARE, "external_reference": "FAKE-001",
            "category": "Product quality", "supplier": "Fictional supplier", "description": "Illustrative complaint summary",
        })
        self.assertEqual(result.status_code, 201, result.data)
        endpoint = f"/api/v1/stakeholder-records/{result.data['id']}/review/"
        self.assertEqual(self.client.post(endpoint, {"status": "accepted", "response": "Review"}).status_code, 404)
        self.client.force_authenticate(self.supervisor)
        self.assertEqual(self.client.post(endpoint, {"status": "accepted", "response": "Verified register"}).status_code, 200)

    def test_spreadsheet_preview_and_commit(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        actor = self.create_actor("batch-stakeholder", Role.STAKEHOLDER)
        organisation = Organisation.objects.create(
            name="Fictional batch organisation", kind=Organisation.Type.STAKEHOLDER,
            registry_number="FICTIONAL-B", verified_at=timezone.now(), verified_by=self.admin,
        )
        Membership.objects.create(user=actor, organisation=organisation, approved_by=self.admin)
        self.client.force_authenticate(actor)
        endpoint = "/api/v1/stakeholder-records/import/"
        content = b"external_reference,province,category,supplier,description\nREF-1,harare,Product quality,Fictional,Sample case\n"
        def file():
            return SimpleUploadedFile("records.csv", content)
        preview = self.client.post(endpoint, {"organisation": organisation.pk, "file": file()})
        self.assertEqual(preview.status_code, 200, preview.data)
        self.assertEqual(preview.data["valid"], 1)
        self.assertEqual(self.client.get("/api/v1/stakeholder-records/").data["count"], 0)
        result = self.client.post(endpoint, {"organisation": organisation.pk, "file": file(),
            "confirm": "true", "digest": preview.data["digest"]})
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(self.client.get("/api/v1/stakeholder-records/").data["count"], 1)
