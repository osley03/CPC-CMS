from django.db import migrations


LEGACY_STAFF_ROLES = {
    "intake", "officer", "investigator", "mediator", "supervisor", "manager",
    "legal", "compliance", "executive", "supplier", "stakeholder", "auditor",
    "super_admin",
}


def consolidate_staff_roles(apps, schema_editor):
    Grant = apps.get_model("accounts", "Grant")
    for grant in Grant.objects.filter(role__in=LEGACY_STAFF_ROLES).iterator():
        if Grant.objects.filter(user_id=grant.user_id, role="administrator", province="").exists():
            grant.delete()
            continue
        grant.role = "administrator"
        grant.province = ""
        grant.save(update_fields=["role", "province"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_consumerprofile")]

    operations = [migrations.RunPython(consolidate_staff_roles, migrations.RunPython.noop)]
