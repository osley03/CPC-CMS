from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Grant, Province, Role
from apps.complaints.models import SpecialistAssignment
from apps.complaints.services import submit
from apps.partners.models import Disclosure, Membership, Organisation


class MediationTests(TestCase):
    def actor(self, role, province=""):
        user = get_user_model().objects.create_user(username=role)
        Grant.objects.create(user=user, role=role, province=province)
        return user

    def test_only_consumer_and_disclosed_supplier_can_accept_terms(self):
        consumer = self.actor(Role.CONSUMER)
        mediator = self.actor(Role.MEDIATOR, Province.HARARE)
        supplier = self.actor(Role.SUPPLIER)
        supervisor = self.actor(Role.SUPERVISOR, Province.HARARE)
        case = submit(consumer, {"subject": "Fictional complaint", "supplier": "Fictional supplier",
            "province": Province.HARARE, "description": "Illustrative case", "requested_remedy": "Repair"})
        SpecialistAssignment.objects.create(complaint=case, user=mediator, role=Role.MEDIATOR)
        org = Organisation.objects.create(name="Fictional supplier", kind=Role.SUPPLIER, registry_number="M-1",
            verified_at=timezone.now(), verified_by=supervisor)
        Membership.objects.create(user=supplier, organisation=org, approved_by=supervisor)
        disclosure = Disclosure.objects.create(complaint=case, supplier=org, officer=supervisor,
            summary="Disclosed details", deadline=timezone.localdate())
        endpoint = f"/api/v1/complaints/{case.reference}/mediation/"
        external = f"/api/v1/supplier-disclosures/{disclosure.pk}/mediation/"
        client = APIClient()
        client.force_authenticate(mediator)
        self.assertEqual(client.post(endpoint, {"operation": "start", "disclosure": disclosure.pk}).status_code, 201)
        self.assertEqual(client.post(endpoint, {"operation": "proposal", "terms": "Fictional repair"}).status_code, 201)
        proposal = client.get(endpoint).data["case"]["proposals"][0]["id"]
        client.force_authenticate(supervisor)
        self.assertEqual(client.post(endpoint, {"operation": "decision", "proposal": proposal, "decision": "accept"}).status_code, 403)
        client.force_authenticate(consumer)
        self.assertEqual(client.post(endpoint, {"operation": "decision", "proposal": proposal, "decision": "accept"}).status_code, 201)
        self.assertEqual(client.get(endpoint).data["case"]["result"], "open")
        client.force_authenticate(supplier)
        self.assertEqual(client.get(endpoint).status_code, 404)
        self.assertEqual(client.post(external, {"proposal": proposal, "decision": "accept"}).status_code, 201)
        self.assertEqual(client.get(external).data["case"]["result"], "agreed")
