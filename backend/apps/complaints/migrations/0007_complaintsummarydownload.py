from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("complaints", "0006_conflictdeclaration"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ComplaintSummaryDownload",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("actor", models.ForeignKey(on_delete=models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("complaint", models.ForeignKey(on_delete=models.deletion.PROTECT, to="complaints.complaint")),
            ],
        ),
    ]
