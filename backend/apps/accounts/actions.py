from smtplib import SMTPException
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import PasswordResetTokenGenerator, default_token_generator
from django.core.mail import send_mail
from django.db import transaction

from .models import Verification


class VerificationToken(PasswordResetTokenGenerator):
    key_salt = "icpcms.accounts.verification"

    def _make_hash_value(self, user, timestamp):
        return f"{user.pk}:{user.email}:{user.password}:{timestamp}"


verification_token = VerificationToken()


def account_link(user, operation):
    generator = verification_token if operation == "verify" else default_token_generator
    query = urlencode({"uid": user.pk, "token": generator.make_token(user)})
    return f"{settings.PUBLIC_APP_URL}/{operation}?{query}"


def send_account_link(user, operation):
    link = account_link(user, operation)
    title = "Verify your email address" if operation == "verify" else "Reset your account password"
    try:
        send_mail(title, f"{title}\n\n{link}\n\nIgnore this email if you did not request it.",
                  settings.DEFAULT_FROM_EMAIL, [user.email])
    except (SMTPException, OSError):
        return False
    return True


def verified(user):
    return Verification.objects.filter(user=user, email=user.email).exists()


def find_user(uid, *, lock=False):
    if not isinstance(uid, str) or not uid.isascii() or not uid.isdecimal() or len(uid) > 18:
        return None
    users = get_user_model().objects.filter(is_active=True)
    if lock:
        users = users.select_for_update()
    return users.filter(pk=int(uid)).first()


@transaction.atomic
def confirm_email(uid, token):
    user = find_user(uid, lock=True)
    if user is None or not verification_token.check_token(user, token):
        return False
    Verification.objects.update_or_create(user=user, defaults={"email": user.email})
    return True
