from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from .monitoring import init_sentry


class SentryMonitoringTests(SimpleTestCase):
    @override_settings(SENTRY_DSN="")
    def test_sentry_is_disabled_without_a_dsn(self):
        with patch("sentry_sdk.init") as init:
            self.assertFalse(init_sentry())
        init.assert_not_called()

    @override_settings(
        SENTRY_DSN="https://token@example.invalid/1",
        SENTRY_ENVIRONMENT="test",
        SENTRY_RELEASE="test-release",
        SENTRY_TRACES_SAMPLE_RATE=0.1,
    )
    @patch("sentry_sdk.init")
    def test_sentry_initializes_without_pii(self, init):
        self.assertTrue(init_sentry())

        init.assert_called_once()
        kwargs = init.call_args.kwargs
        self.assertEqual(kwargs["environment"], "test")
        self.assertEqual(kwargs["release"], "test-release")
        self.assertEqual(kwargs["traces_sample_rate"], 0.1)
        self.assertFalse(kwargs["send_default_pii"])
        self.assertTrue(kwargs["integrations"])
