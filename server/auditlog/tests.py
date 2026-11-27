from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from vault.models import DesignatedPerson, VaultEntry

from .models import AuditEvent


class AuditLogTests(TestCase):
    password = "CorrectHorseBatteryStaple42"

    def setUp(self):
        self.user = User.objects.create_user(email="audit@example.com", password=self.password)
        self.client.force_login(self.user)

    def actions(self):
        return list(AuditEvent.objects.filter(user=self.user).values_list("action", flat=True))

    def test_login_and_logout_are_recorded(self):
        self.client.logout()

        self.client.post(
            reverse("accounts:login"),
            {"username": self.user.email, "password": self.password},
        )
        self.assertIn(AuditEvent.Action.LOGIN, self.actions())

        self.client.post(reverse("accounts:logout"))
        self.assertIn(AuditEvent.Action.LOGOUT, self.actions())

    def test_vault_actions_are_recorded_without_sensitive_details(self):
        self.client.get(reverse("vault:overview"))
        self.assertIn(AuditEvent.Action.VAULT_VIEW, self.actions())

        self.client.post(
            reverse("vault:add"),
            {"category": "banks", "name": "Joint checking", "detail": "Very secret detail"},
        )
        create = AuditEvent.objects.get(user=self.user, action=AuditEvent.Action.ENTRY_CREATE)
        self.assertIn("Joint checking", create.summary)
        self.assertNotIn("Very secret detail", create.summary)

        entry = VaultEntry.objects.get(user=self.user, name="Joint checking")
        self.client.post(
            reverse("vault:edit", args=[entry.pk]),
            {"category": "banks", "name": "Joint checking", "detail": "Changed"},
        )
        self.assertIn(AuditEvent.Action.ENTRY_UPDATE, self.actions())

        self.client.post(reverse("vault:delete", args=[entry.pk]))
        self.assertIn(AuditEvent.Action.ENTRY_DELETE, self.actions())

    def test_seed_and_designated_person_actions_are_recorded(self):
        self.client.post(reverse("vault:seed"))
        self.assertIn(AuditEvent.Action.SEED, self.actions())

        self.client.post(
            reverse("vault:person_add"),
            {
                "full_name": "Jamie Reed",
                "email": "jamie@example.com",
                "relationship": "Daughter",
                "categories": ["banks", "wills"],
                "note": "Call first.",
            },
        )
        self.assertIn(AuditEvent.Action.PERSON_CREATE, self.actions())

        person = DesignatedPerson.objects.get(user=self.user)
        self.client.post(
            reverse("vault:person_edit", args=[person.pk]),
            {
                "full_name": "Jamie Reed",
                "email": "jamie@example.com",
                "relationship": "Daughter",
                "categories": ["banks"],
                "note": "Updated.",
            },
        )
        self.assertIn(AuditEvent.Action.PERSON_UPDATE, self.actions())

        self.client.post(reverse("vault:person_delete", args=[person.pk]))
        self.assertIn(AuditEvent.Action.PERSON_DELETE, self.actions())

    def test_activity_page_is_scoped_to_the_signed_in_user(self):
        other = User.objects.create_user(email="other@example.com", password=self.password)
        AuditEvent.objects.create(
            user=other,
            action=AuditEvent.Action.VAULT_VIEW,
            summary="Someone else's activity",
        )
        AuditEvent.objects.create(
            user=self.user,
            action=AuditEvent.Action.VAULT_VIEW,
            summary="My own activity",
        )

        response = self.client.get(reverse("auditlog:activity"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "My own activity")
        self.assertNotContains(response, "Someone else's activity")

    def test_activity_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("auditlog:activity"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)
