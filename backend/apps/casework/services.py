from rest_framework.exceptions import PermissionDenied, ValidationError

from django.contrib.auth import get_user_model

from apps.accounts.models import Role
from apps.accounts.access import administrator_permissions
from apps.complaints.models import ConflictDeclaration, Status
from apps.notifications.services import record_notice
from .models import Entry

Kind = Entry.Kind
STAFF_READERS = {Role.INTAKE, Role.SUPERVISOR, Role.COMPLIANCE}
CLOSED = {Status.CLOSED, Status.REJECTED}
CONSUMER_OUTCOMES = {Status.VERIFIED, Status.CLOSED}
PUBLIC_KINDS = {Kind.MESSAGE, Kind.REQUEST, Kind.RESPONSE, Kind.APPOINTMENT, Kind.REMEDY, Kind.REVIEW, Kind.REOPEN}

STAFF_ACTIONS = {
    Role.INTAKE: {Kind.MESSAGE, Kind.REQUEST},
    Role.OFFICER: {Kind.MESSAGE, Kind.REQUEST, Kind.INVESTIGATION, Kind.SUPPLIER, Kind.TASK, Kind.APPOINTMENT, Kind.ESCALATION},
    Role.SUPERVISOR: {Kind.MESSAGE, Kind.REQUEST, Kind.MEDIATION, Kind.REFERRAL, Kind.ESCALATION, Kind.APPOINTMENT, Kind.TASK},
    Role.MANAGER: {Kind.ESCALATION, Kind.TASK},
    Role.INVESTIGATOR: {Kind.INVESTIGATION, Kind.APPOINTMENT, Kind.TASK},
    Role.MEDIATOR: {Kind.MEDIATION, Kind.APPOINTMENT, Kind.TASK},
    Role.LEGAL: {Kind.REFERRAL, Kind.TASK},
    Role.COMPLIANCE: {Kind.MESSAGE, Kind.REQUEST, Kind.APPOINTMENT, Kind.ESCALATION},
}


def case_roles(user, complaint):
    if ConflictDeclaration.objects.filter(complaint=complaint, administrator=user, recused_at__isnull=False).exists():
        return set()
    if user.grants.filter(role=Role.ADMIN).exists():
        permissions = administrator_permissions(user)
        roles = set()
        if "complaint_operations" in permissions:
            roles.update({Role.INTAKE, Role.OFFICER, Role.SUPERVISOR, Role.MANAGER})
        if "investigation" in permissions:
            roles.add(Role.INVESTIGATOR)
        if "mediation" in permissions:
            roles.add(Role.MEDIATOR)
        if "legal" in permissions:
            roles.add(Role.LEGAL)
        if "compliance" in permissions:
            roles.add(Role.COMPLIANCE)
        return roles
    roles = set(user.grants.filter(province=complaint.province).values_list("role", flat=True)) & STAFF_ACTIONS.keys()
    specialist_roles = {Role.INVESTIGATOR, Role.MEDIATOR, Role.LEGAL}
    assigned = set(complaint.specialists.filter(user=user).values_list("role", flat=True))
    roles -= specialist_roles - assigned
    if complaint.officer_id != user.pk:
        roles.discard(Role.OFFICER)
    if complaint.consumer_id == user.pk and user.grants.filter(role=Role.CONSUMER).exists():
        roles.add(Role.CONSUMER)
    return roles


def capabilities(complaint, roles):
    actions = set()
    if complaint.status not in CLOSED:
        for role in roles & STAFF_ACTIONS.keys():
            actions.update(STAFF_ACTIONS[role])
        if Role.CONSUMER in roles:
            actions.update({Kind.MESSAGE, Kind.RESPONSE, Kind.APPOINTMENT})
    if Role.CONSUMER in roles and complaint.status in CONSUMER_OUTCOMES:
        actions.update({Kind.REMEDY, Kind.REVIEW})
    if Role.CONSUMER in roles and complaint.status in CLOSED:
        actions.update({Kind.REVIEW, Kind.REOPEN})
    if complaint.casework.filter(kind=Kind.REMEDY).exists():
        actions.discard(Kind.REMEDY)
    return sorted(actions)


def entries_for(complaint, roles):
    entries = complaint.casework.all()
    if roles & STAFF_ACTIONS.keys():
        return entries
    if Role.CONSUMER in roles:
        return entries.filter(consumer_visible=True)
    return entries.none()


def task_assignees(complaint):
    """Active staff who can responsibly receive work on this complaint."""
    staff_roles = [role for role in STAFF_ACTIONS if role != Role.CONSUMER]
    user_ids = set(complaint.specialists.values_list("user_id", flat=True))
    if complaint.officer_id:
        user_ids.add(complaint.officer_id)
    user_ids.update(
        get_user_model().objects.filter(grants__role__in=staff_roles, grants__province=complaint.province)
        .values_list("pk", flat=True)
    )
    user_ids.update(get_user_model().objects.filter(grants__role=Role.ADMIN).values_list("pk", flat=True))
    return get_user_model().objects.filter(pk__in=user_ids, is_active=True).order_by("username")


def add_entry(complaint, user, roles, values):
    kind = values["kind"]
    if kind not in capabilities(complaint, roles):
        raise PermissionDenied("This case activity is unavailable.")
    if kind in {Kind.REFERRAL, Kind.MEDIATION} and not values.get("destination"):
        raise ValidationError({"destination": "Enter the receiving office or mediation team."})
    if kind in {Kind.APPOINTMENT, Kind.TASK} and values.get("due_at") is None:
        raise ValidationError({"due_at": "Enter a date and time."})
    if kind != Kind.TASK:
        for field in ("assigned_to", "priority"):
            values.pop(field, None)
    elif values.get("assigned_to") and not task_assignees(complaint).filter(pk=values["assigned_to"].pk).exists():
        raise ValidationError({"assigned_to": "Choose an active staff member assigned to this complaint area."})
    elif not values.get("assigned_to"):
        values["assigned_to"] = user
    reply_id = values.pop("reply_to", None)
    if kind == Kind.RESPONSE:
        request = entries_for(complaint, roles).filter(pk=reply_id, kind=Kind.REQUEST).first()
        if request is None or request.replies.filter(kind=Kind.RESPONSE).exists():
            raise ValidationError({"reply_to": "Select an outstanding information request."})
        values["reply_to"] = request
    elif reply_id is not None:
        raise ValidationError({"reply_to": "Replies are limited to information requests."})
    entry = Entry.objects.create(complaint=complaint, author=user, consumer_visible=kind in PUBLIC_KINDS, **values)
    if kind == Kind.MESSAGE:
        recipient = complaint.officer if complaint.consumer_id == user.pk else complaint.consumer
        if recipient and recipient.pk != user.pk:
            record_notice(complaint, recipient, f"New message on complaint {complaint.reference}: {entry.subject}")
    if kind == Kind.TASK and entry.assigned_to_id != user.pk:
        record_notice(complaint, entry.assigned_to, f"Task assigned: {entry.subject}")
    return entry
