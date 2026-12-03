from django.conf import settings
from django.db import models

from apps.accounts.models import Province


class District(models.Model):
    name = models.CharField(max_length=120)
    province = models.CharField(max_length=24, choices=Province.choices)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ("province", "name", "pk")
        constraints = [models.UniqueConstraint(fields=["province", "name"], name="unique_district_in_province")]


class Department(models.Model):
    name = models.CharField(max_length=140, unique=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name", "pk")


class RegionalOffice(models.Model):
    name = models.CharField(max_length=140)
    district = models.ForeignKey(District, on_delete=models.PROTECT)
    address = models.CharField(max_length=400, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name", "pk")
        constraints = [models.UniqueConstraint(fields=["district", "name"], name="unique_office_in_district")]


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    guidance = models.TextField(blank=True)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, null=True, blank=True)
    priority = models.CharField(max_length=10, choices=[("normal", "Normal"), ("high", "High"), ("urgent", "Urgent")], default="normal")
    suggested_days = models.PositiveSmallIntegerField(null=True, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name", "pk")


class AdministrativeEvent(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=60)
    target = models.CharField(max_length=120)
    changes = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")


class Committee(models.Model):
    name = models.CharField(max_length=180, unique=True)
    mandate = models.TextField(blank=True)
    province = models.CharField(max_length=24, choices=Province.choices, blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("name", "pk")


class CommitteeMember(models.Model):
    committee = models.ForeignKey(Committee, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["committee", "user"], name="unique_committee_member")]


class CommitteeAssignment(models.Model):
    committee = models.ForeignKey(Committee, on_delete=models.PROTECT, related_name="assignments")
    complaint = models.ForeignKey("complaints.Complaint", on_delete=models.PROTECT, related_name="committee_assignments")
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")


class CommitteeMeeting(models.Model):
    committee = models.ForeignKey(Committee, on_delete=models.CASCADE, related_name="meetings")
    scheduled_for = models.DateTimeField()
    agenda = models.TextField()
    minutes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-scheduled_for", "-pk")
