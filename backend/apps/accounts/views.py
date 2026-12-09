import json
import re
from hmac import compare_digest

import pyotp

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core import signing
from django.core.signing import BadSignature
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods, require_POST

from .actions import confirm_email, find_user, send_account_link, verified
from .access import administrator_permissions
from .models import ADMINISTRATOR_CAPABILITIES, AdministratorProfile, ConsumerProfile, Grant, Role, TotpFactor, Verification
from .security import cipher, quota_allows, verify_totp

User = get_user_model()
TRUSTED_DEVICE_COOKIE = "icpcms_trusted_device"
TRUSTED_DEVICE_AGE = 30 * 24 * 60 * 60


def identity(user):
    if not user.is_authenticated:
        return None
    return {
        "username": user.username,
        "roles": list(user.grants.values_list("role", flat=True).distinct()),
        "permissions": sorted(administrator_permissions(user)),
    }


@ensure_csrf_cookie
@require_http_methods(["GET"])
def session(request):
    return JsonResponse({"user": identity(request.user)})


def payload(request):
    data = json.loads(request.body)
    if not isinstance(data, dict):
        raise ValueError
    return data


def email_address(data):
    email = data.get("email", "")
    if not isinstance(email, str) or len(email) > 150:
        raise ValueError
    email = email.strip().lower()
    validate_email(email)
    return email


def password_value(data):
    password = data.get("password", "")
    if not isinstance(password, str) or not 1 <= len(password) <= 256:
        raise ValueError
    return password


def validate_password_strength(password):
    if (len(password) < 8 or not any(character.isupper() for character in password) or
            not any(character.islower() for character in password) or
            not any(character.isdigit() for character in password) or
            not any(not character.isalnum() for character in password)):
        raise ValidationError("Use at least 8 characters with uppercase, lowercase, number and symbol.")


def contact_quota(request, operation, email, limit):
    # The gateway is the only trusted source of a forwarded client address.
    address = request.META.get("HTTP_X_REAL_IP") if settings.ICPCMS_TRUST_GATEWAY else request.META.get("REMOTE_ADDR")
    return quota_allows(f"{operation}-ip", address, limit * 5) and quota_allows(operation, email, limit)


def limit_response():
    return JsonResponse({"detail": "Too many attempts. Please try again later."}, status=429)


def trusted_device(request, user):
    token = request.COOKIES.get(TRUSTED_DEVICE_COOKIE)
    if not token:
        return False
    try:
        value = signing.loads(token, salt="accounts.trusted-device", max_age=TRUSTED_DEVICE_AGE)
    except BadSignature:
        return False
    return isinstance(value, str) and compare_digest(value, f"{user.pk}:{user.password}")


def remember_device(response, user):
    response.set_cookie(
        TRUSTED_DEVICE_COOKIE,
        signing.dumps(f"{user.pk}:{user.password}", salt="accounts.trusted-device"),
        max_age=TRUSTED_DEVICE_AGE,
        secure=not settings.DEBUG,
        httponly=True,
        samesite="Lax",
    )


@require_POST
def sign_in(request):
    try:
        data = payload(request)
        email, password = email_address(data), password_value(data)
    except (ValueError, ValidationError):
        return JsonResponse({"detail": "Enter a valid email and password."}, status=400)
    if not contact_quota(request, "login", email, 15):
        return limit_response()
    user = authenticate(request, username=email, password=password)
    if user is None:
        return JsonResponse({"detail": "Incorrect email or password."}, status=403)
    if not verified(user):
        return JsonResponse({"detail": "Verify your email address before signing in."}, status=403)
    portal = data.get("portal", "consumer")
    if portal not in {"consumer", "administrator"}:
        return JsonResponse({"detail": "Choose a valid sign-in portal."}, status=400)
    requires_mfa = user.grants.exclude(role=Role.CONSUMER).exists()
    if portal == "administrator" and not user.grants.filter(role=Role.ADMIN).exists():
        return JsonResponse({"detail": "This account does not have Administrator access."}, status=403)
    if portal == "consumer" and user.grants.filter(role=Role.ADMIN).exists():
        return JsonResponse({"detail": "Use the private Administrator sign-in page for this account."}, status=403)
    has_mfa_factor = TotpFactor.objects.filter(user=user).exists()
    completed_mfa = False
    if requires_mfa and has_mfa_factor and not trusted_device(request, user):
        demo = settings.DEBUG and email in {f"{role.value}@demo.example" for role in Role}
        if not demo or TotpFactor.objects.filter(user=user).exists():
            code = data.get("otp")
            if not code:
                return JsonResponse({"mfa_required": True})
            if not verify_totp(user, code):
                return JsonResponse({"detail": "The authenticator code is invalid or expired."}, status=403)
            completed_mfa = True
    login(request, user)
    response = JsonResponse({"user": identity(user)})
    if has_mfa_factor and completed_mfa:
        remember_device(response, user)
    return response


@require_POST
def register(request):
    try:
        data = payload(request)
        email, password = email_address(data), password_value(data)
        first_name, last_name, national_id_number = (
            data.get("first_name"), data.get("last_name"), data.get("national_id_number")
        )
        if not all(isinstance(value, str) and value.strip() for value in (first_name, last_name, national_id_number)):
            return JsonResponse({"detail": "Enter your first name, surname and national ID number."}, status=400)
        first_name, last_name = first_name.strip(), last_name.strip()
        if len(first_name) > 150 or len(last_name) > 150:
            return JsonResponse({"detail": "Names must be 150 characters or fewer."}, status=400)
        compact_id = re.sub(r"\s+", "", national_id_number)
        if not re.fullmatch(r"[0-9]{2}-[0-9]{6}[A-Za-z][0-9]{2}", compact_id):
            return JsonResponse({"detail": "Enter a valid national ID number, for example 63-123456 X63."}, status=400)
        national_id_number = f"{compact_id[:9]} {compact_id[9:].upper()}"
        if ConsumerProfile.objects.filter(national_id_number__iexact=national_id_number).exists():
            return JsonResponse({"detail": "An account already exists for this national ID number."}, status=400)
        if not isinstance(data.get("confirm_password"), str) or data["confirm_password"] != password:
            raise ValueError
        if User.objects.filter(username=email).exists():
            return JsonResponse({"detail": "An account already exists for this email address. Sign in or reset your password."}, status=400)
        if not contact_quota(request, "register", email, 4):
            return limit_response()
        validate_password_strength(password)
        validate_password(password, User(username=email, email=email))
        with transaction.atomic():
            user = User.objects.create_user(
                username=email, email=email, password=password, first_name=first_name, last_name=last_name,
            )
            ConsumerProfile.objects.create(
                user=user,
                full_name=f"{first_name} {last_name}",
                national_id_number=national_id_number,
            )
            Grant.objects.create(user=user, role=Role.CONSUMER)
    except ValidationError as error:
        return JsonResponse({"detail": " ".join(error.messages)}, status=400)
    except ValueError:
        return JsonResponse({"detail": "Enter a valid email and password."}, status=400)
    except IntegrityError:
        return JsonResponse({"detail": "An account could not be created with those details."}, status=400)
    if not send_account_link(user, "verify"):
        return JsonResponse({"created": True, "detail": "Your account was created. Request a new verification email when delivery is available."}, status=201)
    return JsonResponse({"created": True, "detail": "Check your email for a verification link."}, status=201)


@require_POST
@transaction.atomic
def initialize_super_admin(request):
    if Grant.objects.filter(role=Role.ADMIN).count() >= 3:
        return JsonResponse({"detail": "The maximum number of Administrator accounts has been created."}, status=404)
    try:
        data = payload(request)
        email, password = email_address(data), password_value(data)
        token = data.get("bootstrap_token", "")
        if (not settings.ICPCMS_INITIAL_ADMIN_TOKEN or not isinstance(token, str) or
                not compare_digest(token, settings.ICPCMS_INITIAL_ADMIN_TOKEN)):
            return JsonResponse({"detail": "The setup token is invalid."}, status=403)
        if data.get("confirm_password") != password:
            raise ValueError
        if not settings.ICPCMS_TOTP_KEY:
            return JsonResponse({"detail": "Administrator security setup is not configured."}, status=503)
        if not contact_quota(request, "initial-admin", email, 3):
            return limit_response()
        validate_password_strength(password)
        validate_password(password, User(username=email, email=email))
        secret = pyotp.random_base32()
        user = User.objects.create_user(username=email, email=email, password=password)
        Grant.objects.create(user=user, role=Role.ADMIN)
        AdministratorProfile.objects.create(user=user, permissions=list(ADMINISTRATOR_CAPABILITIES))
        Verification.objects.create(user=user, email=email)
        TotpFactor.objects.create(user=user, encrypted_secret=cipher().encrypt(secret.encode("ascii")).decode("ascii"))
    except ValidationError as error:
        return JsonResponse({"detail": " ".join(error.messages)}, status=400)
    except (ValueError, IntegrityError):
        return JsonResponse({"detail": "The administrator account could not be created."}, status=400)
    return JsonResponse({
        "detail": "Administrator created. Add the setup key to your authenticator before signing in.",
        "totp_secret": secret,
    }, status=201)


@require_POST
def verify_email(request):
    try:
        data = payload(request)
        token = data.get("token")
        valid = isinstance(token, str) and len(token) <= 128 and confirm_email(data.get("uid"), token)
    except ValueError:
        valid = False
    if not valid:
        return JsonResponse({"detail": "This verification link is invalid or expired."}, status=400)
    return JsonResponse({"detail": "Email address verified. You can sign in."})


@require_POST
def request_link(request, operation):
    try:
        email = email_address(payload(request))
    except (ValueError, ValidationError):
        return JsonResponse({"detail": "Enter a valid email address."}, status=400)
    if not contact_quota(request, operation, email, 4):
        return limit_response()
    user = User.objects.filter(username=email, is_active=True).first()
    if user and ((operation == "verify" and not verified(user)) or
                 (operation == "reset" and (verified(user) or not user.has_usable_password()))):
        send_account_link(user, operation)
    return JsonResponse({"detail": "If the account is eligible, an email has been sent."})


@require_POST
@transaction.atomic
def reset_password(request):
    try:
        data = payload(request)
        password = password_value(data)
        token = data.get("token")
        user = find_user(data.get("uid"), lock=True)
        if user is None or not isinstance(token, str) or len(token) > 128 or not default_token_generator.check_token(user, token):
            raise ValueError
        validate_password_strength(password)
        validate_password(password, user)
    except ValidationError as error:
        return JsonResponse({"detail": " ".join(error.messages)}, status=400)
    except ValueError:
        return JsonResponse({"detail": "The recovery link or password is invalid."}, status=400)
    initial_password = not user.has_usable_password()
    user.set_password(password)
    user.save(update_fields=["password"])
    if initial_password:
        Verification.objects.update_or_create(user=user, defaults={"email": user.email})
    return JsonResponse({"detail": "Password changed. Sign in with your new password."})


@require_POST
def change_password(request):
    if not request.user.is_authenticated:
        return JsonResponse({"detail": "Sign in before changing your password."}, status=401)
    try:
        data = payload(request)
        current_password = password_value({"password": data.get("current_password", "")})
        new_password = password_value({"password": data.get("new_password", "")})
        if data.get("confirm_password") != new_password:
            raise ValueError
        if not request.user.check_password(current_password):
            return JsonResponse({"detail": "Your current password is incorrect."}, status=400)
        validate_password_strength(new_password)
        validate_password(new_password, request.user)
    except ValidationError as error:
        return JsonResponse({"detail": " ".join(error.messages)}, status=400)
    except ValueError:
        return JsonResponse({"detail": "Enter the current password and matching strong new passwords."}, status=400)
    request.user.set_password(new_password)
    request.user.save(update_fields=["password"])
    update_session_auth_hash(request, request.user)
    return JsonResponse({"detail": "Password changed. Other trusted-device sessions will require a fresh sign-in."})


@require_POST
def sign_out(request):
    logout(request)
    return JsonResponse({"user": None})
