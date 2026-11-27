from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction

import pyotp

from apps.accounts.actions import send_account_link
from apps.accounts.models import Grant, Province, Role, TotpFactor
from apps.accounts.security import cipher

PROVINCIAL = {Role.INTAKE, Role.OFFICER, Role.INVESTIGATOR, Role.MEDIATOR, Role.SUPERVISOR,
              Role.MANAGER, Role.LEGAL, Role.COMPLIANCE}
NATIONAL = {Role.EXECUTIVE, Role.AUDITOR, Role.ADMIN, Role.SUPER_ADMIN, Role.SUPPLIER, Role.STAKEHOLDER}


class Command(BaseCommand):
    help = "Provision a new staff account. Transfer the printed authenticator URI through an approved private channel."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("role", choices=sorted(PROVINCIAL | NATIONAL))
        parser.add_argument("--province", choices=Province.values, default="")

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        role = options["role"]
        province = options["province"]
        if bool(province) != (role in PROVINCIAL):
            raise CommandError("A province is required for provincial roles.")
        if not settings.ICPCMS_TOTP_KEY:
            raise CommandError("Set the dedicated ICPCMS_TOTP_KEY before provisioning staff.")
        try:
            validate_email(email)
            if len(email) > 150:
                raise ValidationError("Address too long.")
            secret = pyotp.random_base32()
            encrypted = cipher().encrypt(secret.encode("ascii")).decode("ascii")
            with transaction.atomic():
                user = get_user_model().objects.create_user(username=email, email=email)
                Grant.objects.create(user=user, role=role, province=province)
                TotpFactor.objects.create(user=user, encrypted_secret=encrypted)
        except (IntegrityError, ValidationError, ValueError) as error:
            raise CommandError("Unable to create staff account. Verify the email, account uniqueness and encryption key.") from error
        delivery_ok = send_account_link(user, "reset")
        self.stdout.write(pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name="ICPCMS"))
        if not delivery_ok:
            self.stderr.write("Initial password email delivery failed. Request account recovery after SMTP is restored.")
