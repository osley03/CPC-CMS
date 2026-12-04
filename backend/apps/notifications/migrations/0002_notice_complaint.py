from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("notifications", "0001_initial")]
    operations = [
        migrations.AlterField(model_name="notice", name="event", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="complaints.workflowevent")),
        migrations.AddField(model_name="notice", name="complaint", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="complaints.complaint")),
        migrations.RunSQL("UPDATE notifications_notice n SET complaint_id = e.complaint_id FROM complaints_workflowevent e WHERE n.event_id = e.id", migrations.RunSQL.noop),
    ]
