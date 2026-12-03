from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("administration", "0002_default_categories"),
        ("complaints", "0005_complaint_due_at"),
    ]

    operations = [
        migrations.CreateModel(name="Committee", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("name", models.CharField(max_length=180, unique=True)), ("mandate", models.TextField(blank=True)),
            ("province", models.CharField(blank=True, choices=[("harare", "Harare"), ("bulawayo", "Bulawayo"), ("manicaland", "Manicaland"), ("mash-central", "Mashonaland Central"), ("mash-east", "Mashonaland East"), ("mash-west", "Mashonaland West"), ("masvingo", "Masvingo"), ("mat-north", "Matabeleland North"), ("mat-south", "Matabeleland South"), ("midlands", "Midlands")], max_length=24)),
            ("active", models.BooleanField(default=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
        ], options={"ordering": ("name", "pk")}),
        migrations.CreateModel(name="CommitteeMember", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")), ("added_at", models.DateTimeField(auto_now_add=True)),
            ("committee", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="members", to="administration.committee")),
            ("user", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="CommitteeMeeting", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")), ("scheduled_for", models.DateTimeField()), ("agenda", models.TextField()), ("minutes", models.TextField(blank=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("committee", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="meetings", to="administration.committee")),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
        ], options={"ordering": ("-scheduled_for", "-pk")}),
        migrations.CreateModel(name="CommitteeAssignment", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")), ("reason", models.TextField(blank=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("assigned_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ("committee", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assignments", to="administration.committee")),
            ("complaint", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="committee_assignments", to="complaints.complaint")),
        ], options={"ordering": ("-created_at", "-pk")}),
        migrations.AddConstraint(model_name="committeemember", constraint=models.UniqueConstraint(fields=("committee", "user"), name="unique_committee_member")),
    ]
