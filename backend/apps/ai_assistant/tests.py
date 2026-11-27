from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import Grant, Province, Role
from apps.complaints.services import submit


class AdvisoryTests(TestCase):
    @override_settings(ICPCMS_AI_URL="http://approved.internal", ICPCMS_AI_MODEL="approved-model",
                       ICPCMS_AI_APPROVAL="DEV-TEST")
    def test_advice_requires_scope_redaction_and_separate_human_review(self):
        users = get_user_model().objects
        consumer = users.create_user(username="advice-consumer")
        officer = users.create_user(username="advice-officer")
        supervisor = users.create_user(username="advice-supervisor")
        Grant.objects.create(user=consumer, role=Role.CONSUMER)
        Grant.objects.create(user=officer, role=Role.OFFICER, province=Province.HARARE)
        Grant.objects.create(user=supervisor, role=Role.SUPERVISOR, province=Province.HARARE)
        complaint = submit(consumer, {"subject": "Illustrative case", "supplier": "Fictional supplier",
            "province": Province.HARARE, "description": "Fictional details", "requested_remedy": "Repair"})
        complaint.officer = officer
        complaint.save(update_fields=["officer"])
        url = f"/api/v1/complaints/{complaint.reference}/advice/"
        client = APIClient()
        client.force_authenticate(consumer)
        self.assertEqual(client.get(url).status_code, 403)
        client.force_authenticate(officer)
        with patch("apps.ai_assistant.api.suggest", return_value="Illustrative suggestion") as provider:
            data = {"mode": "summary", "excerpt": "Redacted test input", "redacted": False}
            self.assertEqual(client.post(url, data, format="json").status_code, 400)
            provider.assert_not_called()
            result = client.post(url, {**data, "redacted": True}, format="json")
            self.assertEqual(result.status_code, 201, result.data)
        review = url + str(result.data["id"]) + "/review/"
        self.assertEqual(client.post(review, {"decision": "accepted"}).status_code, 403)
        client.force_authenticate(supervisor)
        self.assertEqual(client.post(review, {"decision": "accepted"}).status_code, 204)
        complaint.refresh_from_db()
        self.assertEqual(complaint.status, "submitted")
