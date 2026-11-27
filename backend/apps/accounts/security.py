import hashlib
from datetime import timedelta

import pyotp
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import AuthQuota, TotpFactor


def cipher():
    return Fernet(settings.ICPCMS_TOTP_KEY.encode("ascii"))


def quota_allows(operation, identity, limit):
    now = timezone.now()
    key = salted_hmac("icpcms.auth.quota", f"{operation}:{identity}", algorithm="sha256").hexdigest()
    with transaction.atomic():
        quota, _ = AuthQuota.objects.select_for_update().get_or_create(key=key, defaults={"from_time": now})
        if now - quota.from_time >= timedelta(minutes=15):
            quota.from_time = now
            quota.count = 0
        if quota.count >= limit:
            return False
        quota.count += 1
        quota.save(update_fields=["count", "from_time"])
    return True


@transaction.atomic
def verify_totp(user, code):
    if not isinstance(code, str) or len(code) != 6 or not code.isascii() or not code.isdecimal():
        return False
    factor = TotpFactor.objects.select_for_update().filter(user=user).first()
    if factor is None or not settings.ICPCMS_TOTP_KEY:
        return False
    try:
        secret = cipher().decrypt(factor.encrypted_secret.encode("ascii")).decode("ascii")
    except (InvalidToken, ValueError):
        return False
    current = int(timezone.now().timestamp()) // 30
    totp = pyotp.TOTP(secret, digest=hashlib.sha1)
    for counter in (current, current - 1, current + 1):
        if counter > factor.last_used and pyotp.utils.strings_equal(totp.generate_otp(counter), code):
            factor.last_used = counter
            factor.save(update_fields=["last_used"])
            return True
    return False
