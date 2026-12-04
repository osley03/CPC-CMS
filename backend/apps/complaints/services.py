from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.accounts.models import Role
from apps.casework.models import Entry, Remedy
from apps.notifications.services import record_workflow

from .models import Complaint, ConflictDeclaration, SpecialistAssignment, Status, WorkflowEvent

TRANSITIONS = {
    Status.SUBMITTED: {Status.ACCEPTED: Role.INTAKE, Status.REJECTED: Role.INTAKE},
    Status.ACCEPTED: {Status.ASSIGNED: Role.SUPERVISOR},
    Status.ASSIGNED: {Status.INVESTIGATING: Role.OFFICER},
    Status.INVESTIGATING: {Status.PROPOSED: Role.OFFICER},
    Status.PROPOSED: {Status.APPROVED: Role.SUPERVISOR},
    Status.APPROVED: {Status.VERIFIED: Role.COMPLIANCE},
    Status.VERIFIED: {Status.CLOSED: Role.SUPERVISOR},
}


def visible_to(user):
    grants = user.grants.all()
    if grants.filter(role=Role.ADMIN).exists():
        return Complaint.objects.all()
    provincial = grants.filter(role__in=[Role.INTAKE, Role.SUPERVISOR, Role.COMPLIANCE, Role.MANAGER]).values("province")
    officer = grants.filter(role=Role.OFFICER).values("province")
    scope = Q(province__in=provincial) | Q(officer=user, province__in=officer)
    if grants.filter(role=Role.CONSUMER).exists():
        scope |= Q(consumer=user)
    scoped_specialist_grant = grants.filter(role=OuterRef("role"), province=OuterRef("complaint__province"))
    specialist = SpecialistAssignment.objects.filter(complaint_id=OuterRef("pk"), user=user).filter(
        Exists(scoped_specialist_grant),
    )
    # A delegated task grants its assignee access to the specific case only; it
    # does not broaden the user's provincial complaint access.
    delegated_task = Entry.objects.filter(complaint_id=OuterRef("pk"), kind=Entry.Kind.TASK, assigned_to=user)
    return Complaint.objects.filter(scope | Q(Exists(specialist)) | Q(Exists(delegated_task)))


def allowed_actions(user, complaint):
    if ConflictDeclaration.objects.filter(complaint=complaint, administrator=user, recused_at__isnull=False).exists():
        return []
    roles = set(user.grants.filter(province=complaint.province).values_list("role", flat=True))
    if user.grants.filter(role=Role.ADMIN).exists():
        return list(TRANSITIONS.get(complaint.status, {}))
    if complaint.officer_id != user.pk:
        roles.discard(Role.OFFICER)
    return [target for target, role in TRANSITIONS.get(complaint.status, {}).items() if role in roles]


@transaction.atomic
def submit(user, values, *, actor=None):
    details = values.get("submission_details") or {}
    category_name = details.get("category") if isinstance(details, dict) else None
    if category_name:
        # Import here to keep complaint submission independent of administration app loading.
        from apps.administration.models import Category
        target_days = Category.objects.filter(name=category_name, active=True).values_list("suggested_days", flat=True).first()
        if target_days is not None:
            values["due_at"] = timezone.localdate() + timedelta(days=target_days)
    complaint = Complaint.objects.create(consumer=user, **values)
    event = WorkflowEvent.objects.create(complaint=complaint, actor=actor or user, after=complaint.status)
    record_workflow(event)
    return complaint


@transaction.atomic
def transition(user, reference, target, note="", officer=None, public_summary=""):
    try:
        complaint = visible_to(user).select_for_update().get(reference=reference)
    except Complaint.DoesNotExist:
        raise NotFound()
    if target not in allowed_actions(user, complaint):
        raise ValidationError({"target": "This transition is unavailable."})
    if target in {Status.REJECTED, Status.PROPOSED, Status.VERIFIED, Status.CLOSED} and not note:
        raise ValidationError({"note": "Record the reason, remedy, verification or outcome."})
    if target == Status.ASSIGNED:
        candidate = get_user_model().objects.filter(
            pk=officer, is_active=True, grants__role=Role.ADMIN
        ).first()
        if candidate is None:
            raise ValidationError({"officer": "Select an active Administrator."})
        complaint.officer = candidate
    elif officer is not None:
        raise ValidationError({"officer": "Officer is only accepted during assignment."})
    outstanding = complaint.remedies.exclude(state=Remedy.State.ARCHIVED)
    if target == Status.PROPOSED and complaint.submission_details and not outstanding.exists():
        raise ValidationError({"target": "Record at least one proposed remedy before submitting for approval."})
    if target == Status.APPROVED:
        outstanding.filter(state=Remedy.State.PROPOSED).update(state=Remedy.State.AGREED)
    if target == Status.VERIFIED and outstanding.exclude(state=Remedy.State.VERIFIED).exists():
        raise ValidationError({"target": "Verify every agreed obligation before verifying the complaint."})
    previous = complaint.status
    complaint.status = target
    complaint.save(update_fields=["status", "officer", "updated_at"])
    event = WorkflowEvent.objects.create(
        complaint=complaint, actor=user, before=previous, after=target, note=note,
        public_summary=public_summary, officer=complaint.officer
    )
    record_workflow(event)
    return complaint
