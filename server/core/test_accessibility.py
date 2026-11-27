import re
from html.parser import HTMLParser

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from release.models import ReleasePlan, ReleaseRequest
from release.tokens import make_access_token
from vault.models import DesignatedPerson, VaultEntry

TAG_RE = re.compile(r"<[^>]+>")


def text_content(fragment):
    return re.sub(r"\s+", " ", TAG_RE.sub(" ", fragment)).strip()


class PageStructureParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lang = None
        self.title = ""
        self.h1_count = 0
        self.images = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "html":
            self.lang = attrs.get("lang")
        elif tag == "title":
            self.in_title = True
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "img":
            self.images.append(attrs)

    def handle_startendtag(self, tag, attrs):
        if tag == "img":
            self.images.append(dict(attrs))

    def handle_data(self, data):
        if self.in_title:
            self.title += data

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False


class AccessibilityStructureTests(TestCase):
    password = "CorrectHorseBatteryStaple42"

    def setUp(self):
        self.user = User.objects.create_user(
            email="a11y@example.com",
            password=self.password,
            full_name="Accessibility Owner",
        )
        self.entry = VaultEntry.objects.create(
            user=self.user,
            category="banks",
            name="Joint checking",
            detail="Bank detail",
        )
        self.person = DesignatedPerson.objects.create(
            user=self.user,
            full_name="Jamie Reed",
            email="jamie@example.com",
            categories=["banks"],
        )
        self.plan = ReleasePlan.objects.create(
            user=self.user,
            armed=True,
        )
        self.release_request = ReleaseRequest.objects.create(
            plan=self.plan,
            designated_person=self.person,
            requester_email=self.person.email,
            status=ReleaseRequest.Status.APPROVED,
        )
        self.access_token = make_access_token(self.release_request)

    def audit_page(self, url, client):
        response = client.get(url)
        self.assertEqual(response.status_code, 200, url)
        html = response.content.decode()

        parser = PageStructureParser()
        parser.feed(html)

        self.assertTrue(parser.lang, f"{url}: missing html lang")
        self.assertTrue(parser.title.strip(), f"{url}: missing title")
        self.assertEqual(parser.h1_count, 1, f"{url}: expected one h1")
        self.assertIn('class="skip-link"', html, f"{url}: missing skip link")

        for image in parser.images:
            self.assertTrue(
                "alt" in image or image.get("aria-hidden") == "true",
                f"{url}: image without alt",
            )

        for tag in ("a", "button"):
            pattern = re.compile(fr"<{tag}\b([^>]*)>(.*?)</{tag}>", re.I | re.S)
            for match in pattern.finditer(html):
                attrs, inner = match.group(1), match.group(2)
                named = text_content(inner)
                has_label = "aria-label=" in attrs or "aria-labelledby=" in attrs or "title=" in attrs
                if not named and not has_label:
                    self.fail(f"{url}: <{tag}> without an accessible name")

        for match in re.finditer(r"<(input|select|textarea)\b([^>]*)>", html, re.I):
            tag = match.group(1).lower()
            attrs_text = match.group(2)
            attrs = dict(
                item
                for item in re.findall(r'([\w:-]+)="([^"]*)"', attrs_text)
            )
            input_type = attrs.get("type", "").lower()
            if tag == "input" and input_type in {"hidden", "submit", "button", "image"}:
                continue
            if attrs.get("aria-label") or attrs.get("aria-labelledby"):
                continue
            control_id = attrs.get("id")
            if control_id and f'for="{control_id}"' in html:
                continue
            self.fail(f"{url}: <{tag}> without a label")

    def test_public_pages_have_basic_structure(self):
        for url in [
            reverse("core:index"),
            reverse("core:about"),
            reverse("core:contact"),
            reverse("core:privacy"),
            reverse("core:terms"),
            reverse("accounts:login"),
            reverse("accounts:register"),
            reverse("accounts:password_reset"),
            reverse("release:request"),
        ]:
            with self.subTest(url=url):
                self.audit_page(url, self.client)

    def test_authenticated_pages_have_basic_structure(self):
        self.client.force_login(self.user)

        for url in [
            reverse("vault:overview"),
            reverse("vault:category", args=["banks"]),
            reverse("vault:people"),
            reverse("vault:person_add"),
            reverse("accounts:security"),
            reverse("accounts:password_change"),
            reverse("accounts:account"),
            reverse("release:plan"),
            reverse("auditlog:activity"),
            reverse("vault:edit", args=[self.entry.pk]),
            reverse("accounts:mfa_setup"),
        ]:
            with self.subTest(url=url):
                self.audit_page(url, self.client)

    def test_release_access_page_has_basic_structure(self):
        self.audit_page(
            reverse("release:access", args=[self.access_token]),
            self.client,
        )
