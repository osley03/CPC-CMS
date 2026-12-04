from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import Grant, Province, Role
from apps.complaints.models import Status
from apps.complaints.services import submit
from .models import Entry


class CaseworkTests(TestCase):
    def actor(self, username, role, province=""):
        user = get_user_model().objects.create_user(username=username)
        Grant.objects.create(user=user, role=role, province=province)
        return user

    def setUp(self):
        self.consumer = self.actor("consumer", Role.CONSUMER)
        self.intake = self.actor("intake", Role.INTAKE, Province.HARARE)
        self.officer = self.actor("officer", Role.OFFICER, Province.HARARE)
        self.other = self.actor("other", Role.CONSUMER)
        self.complaint = submit(self.consumer, {
            "province": Province.HARARE, "subject": "Faulty appliance", "supplier": "Fictional shop",
            "description": "Faulty appliance", "requested_remedy": "Repair",
        })
        self.complaint.officer = self.officer
        self.complaint.save(update_fields=["officer"])
        self.base = f"/api/v1/complaints/{self.complaint.reference}/"
        self.client = APIClient()

    def add(self, kind, **values):
        return self.client.post(self.base + "activity/", {
            "kind": kind, "subject": "Activity", "body": "Details", **values,
        }, format="json")

    def test_information_request_and_receipt(self):
        self.client.force_authenticate(self.intake)
        result = self.add(Entry.Kind.REQUEST)
        self.assertEqual(result.status_code, 201, result.data)
        request_id = result.data["id"]
        self.client.force_authenticate(self.consumer)
        self.assertEqual(self.client.get(self.base + "activity/").data["unread"], 1)
        self.assertEqual(self.client.get("/api/v1/queues/summary/").data["messages"], 1)
        self.assertEqual(self.client.post(self.base + "activity-read/", {"entry": request_id}).status_code, 204)
        self.assertEqual(self.client.get(self.base + "activity/").data["unread"], 0)
        self.assertEqual(self.client.get("/api/v1/queues/summary/").data["messages"], 0)
        self.assertEqual(self.add(Entry.Kind.RESPONSE, reply_to=request_id).status_code, 201)
        self.assertEqual(self.add(Entry.Kind.RESPONSE, reply_to=request_id).status_code, 400)
        self.assertEqual(self.client.get(self.base + "activity/").data["open_requests"], [])

    def test_internal_activity_and_other_complaints_are_private(self):
        self.client.force_authenticate(self.officer)
        result = self.add(Entry.Kind.INVESTIGATION)
        self.assertEqual(result.status_code, 201, result.data)
        self.client.force_authenticate(self.consumer)
        self.assertEqual(self.client.get(self.base + "activity/").data["count"], 0)
        self.assertEqual(self.client.post(self.base + "activity-read/", {"entry": result.data["id"]}).status_code, 404)
        self.assertEqual(self.add(Entry.Kind.INVESTIGATION).status_code, 403)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(self.base + "activity/").status_code, 404)

    def test_activity_kind_filter_scopes_the_case_workspace_tab(self):
        from datetime import timedelta
        from django.utils import timezone

        self.client.force_authenticate(self.officer)
        self.assertEqual(self.add(Entry.Kind.TASK, due_at=(timezone.now() + timedelta(days=1)).isoformat()).status_code, 201)
        self.assertEqual(self.add(Entry.Kind.MESSAGE).status_code, 201)
        tasks = self.client.get(self.base + "activity/?kind=task")
        self.assertEqual(tasks.status_code, 200, tasks.data)
        self.assertEqual([row["kind"] for row in tasks.data["results"]], [Entry.Kind.TASK])
        messages = self.client.get(self.base + "activity/?kind=message")
        self.assertEqual([row["kind"] for row in messages.data["results"]], [Entry.Kind.MESSAGE])
        self.assertEqual(self.client.get(self.base + "activity/?kind=not-a-kind").status_code, 400)

    def test_confirmation_and_survey_require_verified_outcome(self):
        self.client.force_authenticate(self.consumer)
        payload = {"overall": 5, "communication": 4, "resolution": 5}
        self.assertEqual(self.client.post(self.base + "survey/", payload).status_code, 403)
        self.complaint.status = Status.VERIFIED
        self.complaint.save(update_fields=["status"])
        self.assertEqual(self.add(Entry.Kind.REMEDY).status_code, 201)
        self.assertEqual(self.add(Entry.Kind.REMEDY).status_code, 403)
        self.assertEqual(self.client.post(self.base + "survey/", payload).status_code, 201)
        self.assertEqual(self.client.post(self.base + "survey/", payload).status_code, 400)

    def test_appointments_reject_overlap_and_allow_authorised_cancellation(self):
        from datetime import timedelta
        from django.utils import timezone

        self.client.force_authenticate(self.officer)
        start = timezone.now() + timedelta(days=1)
        end = start + timedelta(hours=1)
        appointment = self.add(Entry.Kind.APPOINTMENT, due_at=start.isoformat(), end_at=end.isoformat())
        self.assertEqual(appointment.status_code, 201, appointment.data)
        conflict = self.add(Entry.Kind.APPOINTMENT, due_at=start.isoformat(), end_at=end.isoformat())
        self.assertEqual(conflict.status_code, 400)
        cancellation = self.base + f"activity/{appointment.data['id']}/schedule/"
        self.client.force_authenticate(self.consumer)
        self.assertEqual(self.client.post(cancellation, {"operation": "cancel", "reason": "Conflict"}).status_code, 403)
        self.client.force_authenticate(self.officer)
        self.assertEqual(self.client.post(cancellation, {"operation": "cancel", "reason": "Reschedule needed"}).status_code, 204)
        self.assertEqual(self.add(Entry.Kind.APPOINTMENT, due_at=start.isoformat(), end_at=end.isoformat()).status_code, 201)

    def test_consumer_can_request_and_cancel_own_appointment(self):
        from datetime import timedelta
        from django.utils import timezone

        self.client.force_authenticate(self.consumer)
        start = timezone.now() + timedelta(days=2)
        appointment = self.add(Entry.Kind.APPOINTMENT, due_at=start.isoformat(), end_at=(start + timedelta(hours=1)).isoformat())
        self.assertEqual(appointment.status_code, 201, appointment.data)
        endpoint = self.base + f"activity/{appointment.data['id']}/schedule/"
        self.assertEqual(self.client.post(endpoint, {"operation": "cancel", "reason": "Unavailable"}).status_code, 204)

    def test_intake_assessment_is_private_and_only_intake_can_record(self):
        endpoint = self.base + "assessments/"
        payload = {"jurisdiction": "in_scope", "eligibility": "eligible", "risk": "urgent",
                   "rationale": "Fictional screening rationale"}
        self.client.force_authenticate(self.intake)
        created = self.client.post(endpoint, payload)
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(self.client.get(endpoint).data["results"][0]["risk"], "urgent")
        self.client.force_authenticate(self.consumer)
        self.assertEqual(self.client.get(endpoint).status_code, 403)
        self.client.force_authenticate(self.officer)
        self.assertEqual(self.client.post(endpoint, payload).status_code, 403)

    def test_overdue_task_escalation_is_idempotent_and_provincially_scoped(self):
        from datetime import timedelta
        from django.test import override_settings
        from django.utils import timezone
        from .escalations import escalate_overdue_tasks
        from .models import TaskEscalation

        task = Entry.objects.create(
            complaint=self.complaint, author=self.officer, kind=Entry.Kind.TASK,
            subject="Fictional overdue task", body="Follow up",
            due_at=timezone.now() - timedelta(days=2),
        )
        with override_settings(ICPCMS_ESCALATION_GRACE_HOURS=24):
            escalate_overdue_tasks()
            escalate_overdue_tasks()
        event = TaskEscalation.objects.get(task=task)
        url = f"/api/v1/escalations/{event.pk}/resolve/"
        manager = self.actor("other-province-manager", Role.MANAGER, Province.BULAWAYO)
        self.client.force_authenticate(manager)
        self.assertEqual(self.client.get("/api/v1/escalations/").data["count"], 0)
        self.assertEqual(self.client.post(url, {"resolution": "Wrong province"}).status_code, 404)
        supervisor = self.actor("harare-supervisor", Role.SUPERVISOR, Province.HARARE)
        self.client.force_authenticate(supervisor)
        self.assertEqual(self.client.get("/api/v1/escalations/").data["count"], 1)
        result = self.client.post(url, {"resolution": "Fictional follow-up recorded"})
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(self.client.post(url, {"resolution": "Duplicate"}).status_code, 400)
        event.refresh_from_db()
        self.assertEqual(event.resolved_by, supervisor)

    def test_task_assignment_priority_and_progress_are_tracked(self):
        from datetime import timedelta
        from django.utils import timezone

        colleague = self.actor("task-colleague", Role.OFFICER, Province.HARARE)
        self.client.force_authenticate(self.officer)
        created = self.add(
            Entry.Kind.TASK, due_at=(timezone.now() + timedelta(days=1)).isoformat(),
            assigned_to=colleague.pk, priority=Entry.TaskPriority.URGENT,
        )
        self.assertEqual(created.status_code, 201, created.data)
        task = Entry.objects.get(pk=created.data["id"])
        self.assertEqual(task.assigned_to, colleague)
        self.assertEqual(task.priority, Entry.TaskPriority.URGENT)
        self.client.force_authenticate(colleague)
        updated = self.client.post(
            self.base + f"activity/{task.pk}/task/",
            {"task_status": Entry.TaskStatus.BLOCKED, "completion_note": "Awaiting supplier documents."},
        )
        self.assertEqual(updated.status_code, 204, getattr(updated, "data", None))
        task.refresh_from_db()
        self.assertEqual(task.task_status, Entry.TaskStatus.BLOCKED)
        self.assertEqual(task.completion_note, "Awaiting supplier documents.")

    def test_specialist_investigation_requires_assignment_and_independent_review(self):
        from apps.complaints.models import SpecialistAssignment

        investigator = self.actor("investigator", Role.INVESTIGATOR, Province.HARARE)
        supervisor = self.actor("reviewing-supervisor", Role.SUPERVISOR, Province.HARARE)
        path = self.base + "investigation/"
        self.client.force_authenticate(investigator)
        self.assertEqual(self.client.get(path).status_code, 404)
        SpecialistAssignment.objects.create(complaint=self.complaint, role=Role.INVESTIGATOR, user=investigator)
        for operation in ("plan", "inspection", "interview", "submit"):
            result = self.client.post(path, {"operation": operation, "text": "Fictional investigation record"})
            self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(self.client.post(path, {"operation": "approve", "text": "Unauthorised"}).status_code, 403)
        self.client.force_authenticate(supervisor)
        approved = self.client.post(path, {"operation": "approve", "text": "Fictional independent review"})
        self.assertEqual(approved.status_code, 201, approved.data)
        self.assertEqual(approved.data["state"], "approved")
        self.client.force_authenticate(self.consumer)
        self.assertEqual(self.client.get(path).status_code, 403)

class WorkspaceAccessTests(TestCase):
    def test_consumer_and_administrator_portals_enforce_separate_access(self):
        client = APIClient()
        consumer = get_user_model().objects.create_user(username="consumer-workspace")
        administrator = get_user_model().objects.create_user(username="administrator-workspace")
        Grant.objects.create(user=consumer, role=Role.CONSUMER)
        Grant.objects.create(user=administrator, role=Role.ADMIN)
        client.force_authenticate(consumer)
        self.assertEqual(client.get("/api/v1/profile/").status_code, 200)
        self.assertEqual(client.get("/api/v1/settings/accounts/").status_code, 403)
        client.force_authenticate(administrator)
        self.assertEqual(client.get("/api/v1/settings/accounts/").status_code, 200)
        self.assertEqual(client.get("/api/v1/reports/operations/").status_code, 200)
