from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice

from auditlog.models import AuditEvent
from django_otp.plugins.otp_static.models import StaticDevice

from .models import User
from .recovery import generate_recovery_codes, recovery_code_count


def token_for(device):
    token = TOTP(
        device.bin_key,
        device.step,
        device.t0,
        device.digits,
        device.drift,
    ).token()
    return f"{token:06d}"


class MFATestCase(TestCase):
    password = "CorrectHorseBatteryStaple42"

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email="sam@example.com",
            password=self.password,
            email_verified=True,
        )

    def enable_mfa(self):
        device = TOTPDevice.objects.create(
            user=self.user,
            name="Authenticator app",
            confirmed=True,
        )
        return device

    def sign_in_with_mfa(self, device):
        self.client.post(
            reverse("accounts:login"),
            {"username": self.user.email, "password": self.password},
        )
        return self.client.post(
            reverse("accounts:mfa_verify"),
            {"token": token_for(device)},
        )


class MFASetupTests(MFATestCase):
    def test_setup_enables_mfa_and_unlocks_the_vault(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("accounts:security"))
        self.assertContains(response, "Two-factor authentication")
        self.assertContains(response, "Off")

        response = self.client.get(reverse("accounts:mfa_setup"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Authentication code")

        device = TOTPDevice.objects.get(user=self.user)
        response = self.client.post(
            reverse("accounts:mfa_setup"),
            {"token": token_for(device)},
        )
        self.assertRedirects(
            response,
            reverse("accounts:mfa_recovery_codes"),
            fetch_redirect_response=False,
        )

        device.refresh_from_db()
        self.assertTrue(device.confirmed)
        codes_page = self.client.get(reverse("accounts:mfa_recovery_codes"))
        self.assertContains(codes_page, "Save your recovery codes")
        self.assertEqual(recovery_code_count(self.user), 10)

        security_page = self.client.get(reverse("accounts:security"))
        self.assertContains(security_page, "10 unused recovery codes")

        self.assertEqual(self.client.get(reverse("vault:overview")).status_code, 200)
        self.assertTrue(
            AuditEvent.objects.filter(
                user=self.user,
                action=AuditEvent.Action.MFA_ENABLED,
            ).exists()
        )

    def test_invalid_setup_code_does_not_enable_mfa(self):
        self.client.force_login(self.user)
        self.client.get(reverse("accounts:mfa_setup"))
        device = TOTPDevice.objects.get(user=self.user)

        response = self.client.post(
            reverse("accounts:mfa_setup"),
            {"token": "000000"},
        )
        self.assertEqual(response.status_code, 200)
        device.refresh_from_db()
        self.assertFalse(device.confirmed)

    def test_setup_requires_login(self):
        response = self.client.get(reverse("accounts:mfa_setup"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)


class MFALoginTests(MFATestCase):
    def test_password_login_requires_a_code(self):
        self.enable_mfa()

        response = self.client.post(
            reverse("accounts:login"),
            {"username": self.user.email, "password": self.password},
        )
        self.assertRedirects(response, reverse("accounts:mfa_verify"))

        response = self.client.get(reverse("vault:overview"))
        self.assertRedirects(response, reverse("accounts:mfa_verify"))

    def test_valid_code_opens_the_vault(self):
        device = self.enable_mfa()

        response = self.sign_in_with_mfa(device)
        self.assertRedirects(response, reverse("vault:overview"))
        self.assertEqual(self.client.get(reverse("vault:overview")).status_code, 200)

    def test_recovery_code_can_replace_the_authenticator_code(self):
        self.enable_mfa()
        codes = generate_recovery_codes(self.user)

        self.client.post(
            reverse("accounts:login"),
            {"username": self.user.email, "password": self.password},
        )
        response = self.client.post(
            reverse("accounts:mfa_verify"),
            {"token": codes[0]},
        )
        self.assertRedirects(response, reverse("vault:overview"))
        self.assertEqual(recovery_code_count(self.user), 9)
        self.assertTrue(
            AuditEvent.objects.filter(
                user=self.user,
                action=AuditEvent.Action.MFA_RECOVERY_USED,
            ).exists()
        )

    def test_recovery_code_is_single_use(self):
        self.enable_mfa()
        codes = generate_recovery_codes(self.user)

        self.client.post(
            reverse("accounts:login"),
            {"username": self.user.email, "password": self.password},
        )
        self.client.post(reverse("accounts:mfa_verify"), {"token": codes[0]})
        self.client.post(reverse("accounts:logout"))

        self.client.post(
            reverse("accounts:login"),
            {"username": self.user.email, "password": self.password},
        )
        response = self.client.post(
            reverse("accounts:mfa_verify"),
            {"token": codes[0]},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "not valid")

    def test_invalid_code_is_rejected(self):
        self.enable_mfa()
        self.client.post(
            reverse("accounts:login"),
            {"username": self.user.email, "password": self.password},
        )

        response = self.client.post(
            reverse("accounts:mfa_verify"),
            {"token": "000000"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "not valid")
        self.assertRedirects(
            self.client.get(reverse("vault:overview")),
            reverse("accounts:mfa_verify"),
        )

    def test_mfa_verify_requires_login(self):
        response = self.client.get(reverse("accounts:mfa_verify"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)


class MFADisableTests(MFATestCase):
    def test_disable_with_password_removes_the_device(self):
        device = self.enable_mfa()
        self.sign_in_with_mfa(device)

        response = self.client.post(
            reverse("accounts:mfa_disable"),
            {"password": self.password},
        )
        self.assertRedirects(response, reverse("accounts:security"))
        self.assertFalse(TOTPDevice.objects.filter(user=self.user).exists())
        self.assertFalse(StaticDevice.objects.filter(user=self.user).exists())
        self.assertEqual(self.client.get(reverse("vault:overview")).status_code, 200)
        self.assertTrue(
            AuditEvent.objects.filter(
                user=self.user,
                action=AuditEvent.Action.MFA_DISABLED,
            ).exists()
        )

    def test_regenerate_recovery_codes_invalidates_the_old_set(self):
        device = self.enable_mfa()
        old_codes = generate_recovery_codes(self.user)
        self.sign_in_with_mfa(device)

        response = self.client.post(
            reverse("accounts:mfa_recovery_regenerate"),
            {"password": self.password},
        )
        self.assertRedirects(
            response,
            reverse("accounts:mfa_recovery_codes"),
            fetch_redirect_response=False,
        )
        self.assertEqual(recovery_code_count(self.user), 10)

        page = self.client.get(reverse("accounts:mfa_recovery_codes"))
        self.assertContains(page, "Save your recovery codes")
        self.assertNotContains(page, old_codes[0])

    def test_wrong_password_keeps_mfa_enabled(self):
        device = self.enable_mfa()
        self.sign_in_with_mfa(device)

        response = self.client.post(
            reverse("accounts:mfa_disable"),
            {"password": "wrong-password"},
        )
        self.assertRedirects(response, reverse("accounts:security"))
        self.assertTrue(
            TOTPDevice.objects.filter(user=self.user, confirmed=True).exists()
        )

    def test_password_only_session_cannot_disable_mfa(self):
        self.enable_mfa()
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("accounts:mfa_disable"),
            {"password": self.password},
        )
        self.assertRedirects(response, reverse("accounts:mfa_verify"))
        self.assertTrue(
            TOTPDevice.objects.filter(user=self.user, confirmed=True).exists()
        )
