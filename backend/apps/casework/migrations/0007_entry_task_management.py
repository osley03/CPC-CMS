from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("casework", "0006_investigation_investigationevent"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(model_name="entry", name="assigned_to", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="assigned_casework", to=settings.AUTH_USER_MODEL)),
        migrations.AddField(model_name="entry", name="completion_note", field=models.TextField(blank=True)),
        migrations.AddField(model_name="entry", name="priority", field=models.CharField(choices=[("normal", "Normal"), ("high", "High"), ("urgent", "Urgent")], default="normal", max_length=10)),
        migrations.AddField(model_name="entry", name="task_status", field=models.CharField(choices=[("pending", "Pending"), ("in_progress", "In progress"), ("blocked", "Blocked"), ("completed", "Completed"), ("cancelled", "Cancelled")], default="pending", max_length=16)),
        migrations.RunSQL("UPDATE casework_entry SET assigned_to_id = author_id WHERE kind = 'task' AND assigned_to_id IS NULL", "UPDATE casework_entry SET assigned_to_id = NULL WHERE kind = 'task'"),
        migrations.RunSQL("UPDATE casework_entry SET task_status = CASE WHEN completed_at IS NOT NULL THEN 'completed' WHEN cancelled_at IS NOT NULL THEN 'cancelled' ELSE 'pending' END WHERE kind = 'task'", "UPDATE casework_entry SET task_status = 'pending' WHERE kind = 'task'"),
    ]
