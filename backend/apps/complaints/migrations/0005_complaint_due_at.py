from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("complaints", "0004_complaint_source_acknowledgementdownload")]

    operations = [
        migrations.AddField(
            model_name="complaint",
            name="due_at",
            field=models.DateField(blank=True, db_index=True, null=True),
        ),
    ]
