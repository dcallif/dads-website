import re
from io import StringIO

from django.contrib.auth import authenticate
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from vault.demo import SAMPLE_ENTRIES, SAMPLE_PEOPLE

from .management.commands.create_test_account import DEFAULT_EMAIL, DEFAULT_PASSWORD
from .models import User


class AuthenticationTests(TestCase):
    email = "sam@example.com"
    password = "CorrectHorseBatteryStaple42"

    def setUp(self):
        cache.clear()
        mail.outbox.clear()

    def register(self, **overrides):
        data = {
            "full_name": "Sam Reed",
            "email": self.email,
            "password1": self.password,
            "password2": self.password,
            "terms": "on",
        }
        data.update(overrides)
        return self.client.post(reverse("accounts:register"), data)

    def test_registration_creates_an_unverified_user_and_sends_email(self):
        response = self.register()

        self.assertRedirects(response, reverse("accounts:verify_email"))
        user = User.objects.get(email=self.email)
        self.assertFalse(user.email_verified)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("verify-email", mail.outbox[0].body)

        vault = self.client.get(reverse("vault:overview"))
        self.assertRedirects(vault, reverse("accounts:verify_email"))

    def test_email_verification_link_unlocks_the_vault(self):
        self.register()
        user = User.objects.get(email=self.email)

        match = re.search(r"http://testserver(/verify-email/[^\s]+)", mail.outbox[0].body)
        self.assertIsNotNone(match)

        response = self.client.get(match.group(1))
        self.assertRedirects(response, reverse("vault:overview"))

        user.refresh_from_db()
        self.assertTrue(user.email_verified)

        vault = self.client.get(reverse("vault:overview"))
        self.assertEqual(vault.status_code, 200)
        self.assertContains(vault, "Sam Reed")

    def test_invalid_verification_link_is_rejected(self):
        self.register()
        user = User.objects.get(email=self.email)

        response = self.client.get(
            reverse(
                "accounts:verify_email_confirm",
                kwargs={"uidb64": "bad", "token": "bad"},
            )
        )
        self.assertEqual(response.status_code, 400)
        user.refresh_from_db()
        self.assertFalse(user.email_verified)

    def test_verification_email_can_be_resent(self):
        self.register()
        mail.outbox.clear()

        response = self.client.post(reverse("accounts:verify_email_resend"))
        self.assertRedirects(response, reverse("accounts:verify_email"))
        self.assertEqual(len(mail.outbox), 1)

    def test_unverified_login_redirects_to_verification(self):
        User.objects.create_user(
            email=self.email,
            password=self.password,
            email_verified=False,
        )

        response = self.client.post(
            reverse("accounts:login"),
            {"username": self.email, "password": self.password},
        )
        self.assertRedirects(response, reverse("accounts:verify_email"))

    def test_login_is_throttled(self):
        User.objects.create_user(email=self.email, password=self.password)

        for _ in range(10):
            self.client.post(
                reverse("accounts:login"),
                {"username": self.email, "password": "wrong-password"},
            )

        response = self.client.post(
            reverse("accounts:login"),
            {"username": self.email, "password": self.password},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Too many attempts")

    def test_registration_is_throttled(self):
        for index in range(5):
            self.client.logout()
            self.register(email=f"user{index}@example.com")

        self.client.logout()
        response = self.register(email="blocked@example.com")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Too many attempts")
        self.assertFalse(User.objects.filter(email="blocked@example.com").exists())

    def test_registration_normalizes_email(self):
        self.register(email="Sam@Example.com")

        self.assertTrue(User.objects.filter(email=self.email).exists())

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(email=self.email, password=self.password)
        response = self.register()

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already exists")
        self.assertEqual(User.objects.filter(email=self.email).count(), 1)

    def test_terms_are_required(self):
        response = self.register(terms="")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "accept the terms")
        self.assertFalse(User.objects.filter(email=self.email).exists())

    def test_login_is_case_insensitive(self):
        User.objects.create_user(email=self.email, password=self.password)

        response = self.client.post(
            reverse("accounts:login"),
            {"username": self.email.upper(), "password": self.password},
        )
        self.assertRedirects(response, reverse("vault:overview"))

    def test_login_and_logout(self):
        User.objects.create_user(email=self.email, password=self.password)

        response = self.client.post(
            reverse("accounts:login"),
            {"username": self.email, "password": self.password},
        )
        self.assertRedirects(response, reverse("vault:overview"))

        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("core:index"))

        response = self.client.get(reverse("vault:overview"))
        self.assertEqual(response.status_code, 302)

    def test_test_account_command_creates_a_working_login_and_data(self):
        out = StringIO()
        call_command("create_test_account", stdout=out)

        user = User.objects.get(email=DEFAULT_EMAIL)
        self.assertTrue(user.check_password(DEFAULT_PASSWORD))
        self.assertEqual(
            authenticate(username=DEFAULT_EMAIL, password=DEFAULT_PASSWORD),
            user,
        )
        self.assertEqual(user.vault_entries.count(), len(SAMPLE_ENTRIES))
        self.assertEqual(user.designated_people.count(), len(SAMPLE_PEOPLE))
        self.assertTrue(user.email_verified)
        self.assertFalse(user.totpdevice_set.exists())
        self.assertFalse(user.staticdevice_set.exists())
        self.assertIn(DEFAULT_EMAIL, out.getvalue())

    def test_test_account_command_is_idempotent(self):
        call_command("create_test_account", stdout=StringIO())
        call_command("create_test_account", stdout=StringIO())

        user = User.objects.get(email=DEFAULT_EMAIL)
        self.assertEqual(user.vault_entries.count(), len(SAMPLE_ENTRIES))
        self.assertEqual(user.designated_people.count(), len(SAMPLE_PEOPLE))

    def test_test_account_command_can_skip_sample_data(self):
        call_command("create_test_account", no_data=True, stdout=StringIO())

        user = User.objects.get(email=DEFAULT_EMAIL)
        self.assertEqual(user.vault_entries.count(), 0)
        self.assertEqual(user.designated_people.count(), 0)

    @override_settings(ALLOW_TEST_ACCOUNT=False)
    def test_test_account_command_is_disabled_outside_development(self):
        with self.assertRaises(CommandError):
            call_command("create_test_account", stdout=StringIO())


class PasswordResetTests(TestCase):
    email = "sam@example.com"
    password = "CorrectHorseBatteryStaple42"
    new_password = "NewCorrectHorseBatteryStaple42"

    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.user = User.objects.create_user(
            email=self.email,
            password=self.password,
            email_verified=False,
        )

    def reset_link(self):
        response = self.client.post(reverse("accounts:password_reset"), {"email": self.email})
        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        match = re.search(r"http://testserver(/reset/[^\s]+)", mail.outbox[0].body)
        self.assertIsNotNone(match)
        return match.group(1)

    def test_password_reset_changes_password_and_verifies_email(self):
        link = self.reset_link()

        response = self.client.get(link, follow=True)
        self.assertContains(response, "Choose a new password")
        post_path = response.request["PATH_INFO"]

        response = self.client.post(
            post_path,
            {"new_password1": self.new_password, "new_password2": self.new_password},
        )
        self.assertRedirects(response, reverse("accounts:password_reset_complete"))

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.new_password))
        self.assertTrue(self.user.email_verified)

        response = self.client.post(
            reverse("accounts:login"),
            {"username": self.email, "password": self.new_password},
        )
        self.assertRedirects(response, reverse("vault:overview"))

    def test_unknown_email_does_not_send_a_message(self):
        response = self.client.post(
            reverse("accounts:password_reset"),
            {"email": "nobody@example.com"},
        )
        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 0)

    def test_password_reset_is_throttled(self):
        for _ in range(5):
            self.client.post(reverse("accounts:password_reset"), {"email": self.email})

        response = self.client.post(reverse("accounts:password_reset"), {"email": self.email})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Too many attempts")
