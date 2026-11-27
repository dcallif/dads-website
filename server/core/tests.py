from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse


class PublicPagesTests(TestCase):
    def test_public_pages_render(self):
        for name in [
            "core:index",
            "core:about",
            "core:contact",
            "core:privacy",
            "core:terms",
            "accounts:login",
            "accounts:register",
        ]:
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)

    def test_health_endpoints(self):
        for url in ["/health", "/health/", "/healthz", "/healthz/"]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.content, b"ok")

    @override_settings(SECURE_SSL_REDIRECT=True)
    def test_health_endpoints_are_exempt_from_https_redirect(self):
        for url in ["/health", "/healthz"]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)

    def test_ready_endpoint_checks_the_database(self):
        response = self.client.get("/readyz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"ready")

        with patch("core.views.connection.cursor", side_effect=Exception("database down")):
            response = self.client.get("/readyz")
        self.assertEqual(response.status_code, 503)

    def test_request_id_is_returned_and_echoed(self):
        response = self.client.get("/", HTTP_X_REQUEST_ID="test-request-id")
        self.assertEqual(response["X-Request-ID"], "test-request-id")

        response = self.client.get("/")
        self.assertEqual(len(response["X-Request-ID"]), 32)

    def test_cookie_notice_is_rendered(self):
        response = self.client.get("/")
        self.assertContains(response, "essential cookies")

    def test_robots_disallows_indexing(self):
        response = self.client.get("/robots.txt")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Disallow: /", response.content.decode())

    def test_vault_requires_login(self):
        response = self.client.get(reverse("vault:overview"))
        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={reverse('vault:overview')}",
        )

    def test_legacy_html_urls_redirect(self):
        for old, name in [
            ("/index.html", "core:index"),
            ("/about.html", "core:about"),
            ("/contact.html", "core:contact"),
            ("/privacy.html", "core:privacy"),
            ("/terms.html", "core:terms"),
            ("/login.html", "accounts:login"),
            ("/register.html", "accounts:register"),
            ("/vault.html", "vault:overview"),
        ]:
            with self.subTest(old=old):
                response = self.client.get(old)
                self.assertRedirects(response, reverse(name), fetch_redirect_response=False)
