from django.db import migrations, models
from django.db.models import OuterRef, Subquery
import django.db.models.deletion


def backfill_notice_complaints(apps, schema_editor):
    Notice = apps.get_model("notifications", "Notice")
    WorkflowEvent = apps.get_model("complaints", "WorkflowEvent")
    database = schema_editor.connection.alias
    event_complaints = WorkflowEvent.objects.using(database).filter(
        pk=OuterRef("event_id")
    ).values("complaint_id")[:1]
    Notice.objects.using(database).filter(event_id__isnull=False).update(
        complaint_id=Subquery(event_complaints)
    )


class Migration(migrations.Migration):
    dependencies = [("notifications", "0001_initial")]
    operations = [
        migrations.AlterField(model_name="notice", name="event", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="complaints.workflowevent")),
        migrations.AddField(model_name="notice", name="complaint", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="complaints.complaint")),
        migrations.RunPython(backfill_notice_complaints, migrations.RunPython.noop),
    ]
