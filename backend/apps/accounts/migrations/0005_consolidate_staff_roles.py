from django.db import migrations


def consolidate_staff_roles(apps, schema_editor):
    Grant = apps.get_model("accounts", "Grant")
    # Only the existing protected Super Administrator accounts become Administrators.
    # Other legacy staff grants remain intact for explicit review; this avoids
    # automatically expanding privileged access during consolidation.
    for grant in Grant.objects.filter(role="super_admin").iterator():
        if Grant.objects.filter(user_id=grant.user_id, role="administrator", province="").exists():
            grant.delete()
            continue
        grant.role = "administrator"
        grant.province = ""
        grant.save(update_fields=["role", "province"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_consumerprofile")]

    operations = [migrations.RunPython(consolidate_staff_roles, migrations.RunPython.noop)]
