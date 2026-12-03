from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("complaints", "0005_complaint_due_at"),
    ]

    operations = [
        migrations.CreateModel(name="ConflictDeclaration", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("details", models.TextField()), ("recused_at", models.DateTimeField(blank=True, null=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)), ("updated_at", models.DateTimeField(auto_now=True)),
            ("administrator", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ("complaint", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="conflicts", to="complaints.complaint")),
        ], options={"ordering": ("-created_at", "-pk")}),
        migrations.AddConstraint(model_name="conflictdeclaration", constraint=models.UniqueConstraint(fields=("complaint", "administrator"), name="one_conflict_declaration_per_administrator")),
    ]
