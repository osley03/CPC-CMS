from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import Grant, Province, Role
from apps.administration.models import Category

from .services import submit


class ComplaintDeadlineTests(TestCase):
    def test_active_category_response_target_sets_complaint_deadline(self):
        consumer = get_user_model().objects.create_user(username="deadline-consumer")
        Grant.objects.create(user=consumer, role=Role.CONSUMER)
        Category.objects.create(name="Fictional category", suggested_days=10)
        complaint = submit(consumer, {
            "province": Province.HARARE, "supplier": "Fictional supplier", "subject": "Deadline case",
            "description": "Fictional details", "requested_remedy": "Fictional remedy",
            "submission_details": {"category": "Fictional category"},
        })
        self.assertEqual(complaint.due_at, timezone.localdate() + timedelta(days=10))
