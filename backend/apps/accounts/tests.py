from urllib.parse import parse_qs, urlparse

from django.core import mail
from django.test import Client, TestCase, override_settings

from .models import Role


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SessionTests(TestCase):
    def setUp(self):
        self.browser = Client(enforce_csrf_checks=True)
        self.browser.get("/api/v1/session/")
        self.credentials = {
            "email": "fictional@example.com", "password": "Sample-only-Strong-!217",
            "confirm_password": "Sample-only-Strong-!217", "first_name": "Ada", "last_name": "Moyo",
            "national_id_number": "63-123456 X63",
        }

    def post(self, operation, data):
        return self.browser.post(
            f"/api/v1/{operation}/", data, content_type="application/json",
            HTTP_X_CSRFTOKEN=self.browser.cookies["csrftoken"].value,
        )

    def delivered_link(self):
        link = next(line for line in mail.outbox[-1].body.splitlines() if line.startswith("http"))
        return {key: values[0] for key, values in parse_qs(urlparse(link).query).items()}

    def verify_registration(self):
        self.assertEqual(self.post("register", self.credentials).status_code, 201)
        self.assertEqual(self.post("login", self.credentials).status_code, 403)
        self.assertEqual(self.post("verify", self.delivered_link()).status_code, 200)

    def test_registration_verification_and_session(self):
        self.verify_registration()
        self.assertEqual(self.post("register", self.credentials).status_code, 400)
        result = self.post("login", self.credentials)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["user"]["roles"], [Role.CONSUMER])
        self.assertTrue(result.cookies["sessionid"]["httponly"])
        self.assertEqual(self.post("logout", {}).status_code, 200)
        self.assertIsNone(self.browser.get("/api/v1/session/").json()["user"])

    def test_registration_requires_valid_identity_details(self):
        for field in ("first_name", "last_name", "national_id_number"):
            credentials = {**self.credentials}
            credentials.pop(field)
            self.assertEqual(self.post("register", credentials).status_code, 400)
        invalid_id = {**self.credentials, "national_id_number": "63-123 X63"}
        self.assertEqual(self.post("register", invalid_id).status_code, 400)

    def test_profile_identity_fields_are_returned_but_not_editable(self):
        self.verify_registration()
        self.assertEqual(self.post("login", self.credentials).status_code, 200)
        profile = self.browser.get("/api/v1/profile/").json()
        self.assertEqual(profile["first_name"], "Ada")
        self.assertEqual(profile["last_name"], "Moyo")
        self.assertEqual(profile["national_id_number"], "63-123456 X63")
        response = self.browser.post("/api/v1/profile/", {
            "first_name": "Changed", "last_name": "Name", "full_name": "Changed Name",
            "national_id_number": "12-987654 Z12",
        }, content_type="application/json", HTTP_X_CSRFTOKEN=self.browser.cookies["csrftoken"].value)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["first_name"], "Ada")
        self.assertEqual(response.json()["last_name"], "Moyo")
        self.assertEqual(response.json()["national_id_number"], "63-123456 X63")

    def test_password_recovery_revokes_existing_session(self):
        self.verify_registration()
        self.assertEqual(self.post("login", self.credentials).status_code, 200)
        self.assertEqual(self.post("recovery-email", {"email": self.credentials["email"]}).status_code, 200)
        reset = {**self.delivered_link(), "password": "Changed-Sample-!6420"}
        self.assertEqual(self.post("reset", reset).status_code, 200)
        self.assertEqual(self.post("reset", reset).status_code, 400)
        self.assertIsNone(self.browser.get("/api/v1/session/").json()["user"])
        self.assertEqual(self.post("login", {**self.credentials, "password": reset["password"]}).status_code, 200)

    def test_signed_in_user_can_change_password_with_current_password(self):
        self.verify_registration()
        self.assertEqual(self.post("login", self.credentials).status_code, 200)
        new_password = "Changed-Profile-!6420"
        self.assertEqual(self.post("change-password", {
            "current_password": "incorrect", "new_password": new_password, "confirm_password": new_password,
        }).status_code, 400)
        result = self.post("change-password", {
            "current_password": self.credentials["password"], "new_password": new_password, "confirm_password": new_password,
        })
        self.assertEqual(result.status_code, 200, result.content)
        self.assertIsNotNone(self.browser.get("/api/v1/session/").json()["user"])
        self.assertEqual(self.post("logout", {}).status_code, 200)
        self.assertEqual(self.post("login", self.credentials).status_code, 403)
        self.assertEqual(self.post("login", {**self.credentials, "password": new_password}).status_code, 200)

    def test_staff_factor_is_required_once_per_trusted_device(self):
        import pyotp
        from cryptography.fernet import Fernet
        from django.contrib.auth import get_user_model

        from .models import Grant, Province, TotpFactor
        from .security import cipher

        self.verify_registration()
        user = get_user_model().objects.get(username=self.credentials["email"])
        Grant.objects.create(user=user, role=Role.OFFICER, province=Province.HARARE)
        secret = pyotp.random_base32()
        with override_settings(ICPCMS_TOTP_KEY=Fernet.generate_key().decode("ascii")):
            TotpFactor.objects.create(user=user, encrypted_secret=cipher().encrypt(secret.encode("ascii")).decode("ascii"))
            result = self.post("login", self.credentials)
            self.assertEqual(result.json(), {"mfa_required": True})
            self.assertIsNone(self.browser.get("/api/v1/session/").json()["user"])
            proof = {**self.credentials, "otp": pyotp.TOTP(secret).now()}
            result = self.post("login", proof)
            self.assertEqual(result.status_code, 200)
            self.assertIn("icpcms_trusted_device", result.cookies)
            self.post("logout", {})
            self.assertEqual(self.post("login", self.credentials).status_code, 200)


@override_settings(DEBUG=True)
class DemoAccountSeedTests(TestCase):
    def test_seed_repairs_documented_administrator_account(self):
        from django.contrib.auth import get_user_model
        from django.core.management import call_command

        from .models import Grant

        email = "super_admin@demo.example"
        user = get_user_model().objects.create_user(
            username=email, email=email, password="Outdated-demo-password-123!"
        )
        Grant.objects.create(user=user, role=Role.SUPER_ADMIN)

        call_command("seed_demo")

        user.refresh_from_db()
        self.assertTrue(user.check_password("Fictional-ICPCMS-2026!"))
        self.assertTrue(user.grants.filter(role=Role.ADMIN).exists())
        self.assertFalse(user.grants.filter(role=Role.SUPER_ADMIN).exists())

        response = Client().post("/api/v1/login/", {
            "email": email,
            "password": "Fictional-ICPCMS-2026!",
            "portal": "administrator",
        }, content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn(Role.ADMIN, response.json()["user"]["roles"])
