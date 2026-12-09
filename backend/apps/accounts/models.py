from django.conf import settings
from django.db import models


class Role(models.TextChoices):
    CONSUMER = "consumer", "Consumer"
    INTAKE = "intake", "Customer Service Officer"
    OFFICER = "officer", "Complaints Officer"
    INVESTIGATOR = "investigator", "Investigation Officer"
    MEDIATOR = "mediator", "Mediation Officer"
    SUPERVISOR = "supervisor", "Complaints Supervisor"
    MANAGER = "manager", "Provincial Manager"
    LEGAL = "legal", "Legal Officer"
    COMPLIANCE = "compliance", "Compliance Officer"
    EXECUTIVE = "executive", "Executive Management"
    SUPPLIER = "supplier", "Supplier Representative"
    STAKEHOLDER = "stakeholder", "External Stakeholder"
    AUDITOR = "auditor", "Auditor"
    ADMIN = "administrator", "Administrator"
    # Legacy grants are retained only so historic records can be migrated safely.
    SUPER_ADMIN = "super_admin", "Legacy Super Administrator"


class Province(models.TextChoices):
    HARARE = "harare", "Harare"
    BULAWAYO = "bulawayo", "Bulawayo"
    MANICALAND = "manicaland", "Manicaland"
    CENTRAL = "mash-central", "Mashonaland Central"
    EAST = "mash-east", "Mashonaland East"
    WEST = "mash-west", "Mashonaland West"
    MASVINGO = "masvingo", "Masvingo"
    NORTH = "mat-north", "Matabeleland North"
    SOUTH = "mat-south", "Matabeleland South"
    MIDLANDS = "midlands", "Midlands"


class Grant(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="grants")
    role = models.CharField(max_length=24, choices=Role.choices)
    province = models.CharField(max_length=24, choices=Province.choices, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "role", "province"], name="unique_scoped_grant"),
        ]

class Verification(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    email = models.EmailField()
    verified_at = models.DateTimeField(auto_now=True)

class TotpFactor(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    encrypted_secret = models.CharField(max_length=256)
    last_used = models.BigIntegerField(default=-1)


class AuthQuota(models.Model):
    key = models.CharField(primary_key=True, max_length=64)
    from_time = models.DateTimeField(db_index=True)
    count = models.PositiveSmallIntegerField(default=0)

class ConsumerProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="consumer_profile")
    full_name = models.CharField(max_length=180, blank=True)
    national_id_number = models.CharField(max_length=13, blank=True, null=True, unique=True)
    telephone = models.CharField(max_length=13, blank=True)
    province = models.CharField(max_length=24, choices=Province.choices, blank=True)
    district = models.CharField(max_length=120, blank=True)
    language = models.CharField(max_length=4, choices=[("en", "English"), ("sn", "Shona"), ("nd", "Ndebele")], default="en")
    preferred_contact = models.CharField(max_length=7, choices=[("email", "Email"), ("phone", "Telephone")], default="email")
    workflow_email = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)


ADMINISTRATOR_CAPABILITIES = (
    "complaint_operations", "investigation", "mediation", "legal", "compliance",
    "reporting", "registry", "content", "configuration", "audit",
)


class AdministratorProfile(models.Model):
    """Fine-grained permissions for an account in the shared Administrator portal."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="administrator_profile")
    permissions = models.JSONField(default=list)
    updated_at = models.DateTimeField(auto_now=True)
