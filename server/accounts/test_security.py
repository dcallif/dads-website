from django.test import Client, TestCase
from django.urls import reverse

from auditlog.models import AuditEvent

from .models import User


class AccountSecurityTests(TestCase):
    password = "CorrectHorseBatteryStaple42"
    new_password = "NewCorrectHorseBatteryStaple42"

    def setUp(self):
        self.user = User.objects.create_user(
            email="security@example.com",
            password=self.password,
            email_verified=True,
        )
        self.client.force_login(self.user)

    def change_password(self, old=None, new=None):
        return self.client.post(
            reverse("accounts:password_change"),
            {
                "old_password": old or self.password,
                "new_password1": new or self.new_password,
                "new_password2": new or self.new_password,
            },
        )

    def test_password_change_updates_password_and_keeps_current_session(self):
        response = self.change_password()

        self.assertRedirects(response, reverse("accounts:security"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.new_password))
        self.assertEqual(self.client.get(reverse("accounts:security")).status_code, 200)
        self.assertTrue(
            AuditEvent.objects.filter(
                user=self.user,
                action=AuditEvent.Action.PASSWORD_CHANGED,
            ).exists()
        )

    def test_wrong_current_password_is_rejected(self):
        response = self.change_password(old="wrong-password")

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.password))

    def test_password_change_logs_out_other_sessions(self):
        other_client = Client()
        other_client.force_login(self.user)

        self.change_password()

        self.assertEqual(
            other_client.get(reverse("vault:overview")).status_code,
            302,
        )
        self.assertEqual(
            self.client.get(reverse("vault:overview")).status_code,
            200,
        )

    def test_revoke_sessions_keeps_the_current_session(self):
        other_client = Client()
        other_client.force_login(self.user)

        response = self.client.post(reverse("accounts:revoke_sessions"))

        self.assertRedirects(response, reverse("accounts:security"))
        self.assertEqual(
            other_client.get(reverse("vault:overview")).status_code,
            302,
        )
        self.assertEqual(
            self.client.get(reverse("vault:overview")).status_code,
            200,
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                user=self.user,
                action=AuditEvent.Action.SESSIONS_REVOKED,
            ).exists()
        )

    def test_revoke_sessions_requires_post(self):
        response = self.client.get(reverse("accounts:revoke_sessions"))
        self.assertEqual(response.status_code, 405)
