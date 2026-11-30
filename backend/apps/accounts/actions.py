from smtplib import SMTPException
from html import escape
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
    is_verification = operation == "verify"
    action = "Confirm your email address" if is_verification else "Reset your account password"
    title = f"Consumer Protection Commission — {action}"
    message = (
        "Consumer Protection Commission\n"
        "Complaint Management System\n\n"
        f"{action}\n\n"
        "Thank you for using the Consumer Protection Commission Complaint Management System. "
        f"Use this secure link to {action.lower()}:\n\n{link}\n\n"
        "If you did not request this email, you can safely ignore it.\n\n"
        "Consumer Protection Commission"
    )
    html_message = (
        "<div style=\"font-family:Arial,sans-serif;color:#142b45;max-width:600px;margin:auto\">"
        "<div style=\"background:#0b3d24;color:#fff;padding:24px;border-radius:8px 8px 0 0\">"
        "<h1 style=\"margin:0;font-size:22px\">Consumer Protection Commission</h1>"
        "<p style=\"margin:8px 0 0\">Complaint Management System</p></div>"
        "<div style=\"border:1px solid #e2e8f0;padding:24px;border-radius:0 0 8px 8px\">"
        f"<h2>{escape(action)}</h2>"
        "<p>Thank you for using the Consumer Protection Commission Complaint Management System.</p>"
        f"<p><a href=\"{escape(link, quote=True)}\" style=\"display:inline-block;background:#14532d;color:#fff;padding:12px 18px;border-radius:6px;text-decoration:none\">{escape(action)}</a></p>"
        "<p>If you did not request this email, you can safely ignore it.</p>"
        "</div></div>"
    )
    try:
        send_mail(title, message, settings.DEFAULT_FROM_EMAIL, [user.email], html_message=html_message)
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
