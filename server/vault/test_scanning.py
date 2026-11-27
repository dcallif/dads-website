from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from .scanning import MalwareDetected, UploadScanError, scan_bytes


class UploadScanningTests(SimpleTestCase):
    def test_scanning_is_skipped_without_a_host(self):
        with patch("clamd.ClamdNetworkSocket") as client:
            scan_bytes(b"anything")
        client.assert_not_called()

    @override_settings(CLAMAV_HOST="clamav", CLAMAV_PORT=3310, CLAMAV_TIMEOUT=5)
    @patch("clamd.ClamdNetworkSocket")
    def test_clean_file_passes(self, client):
        client.return_value.instream.return_value = {"stream": ("OK", "")}
        scan_bytes(b"clean")

    @override_settings(CLAMAV_HOST="clamav", CLAMAV_PORT=3310, CLAMAV_TIMEOUT=5)
    @patch("clamd.ClamdNetworkSocket")
    def test_malware_is_detected(self, client):
        client.return_value.instream.return_value = {"stream": ("FOUND", "Eicar-Test")}

        with self.assertRaises(MalwareDetected) as context:
            scan_bytes(b"infected")
        self.assertIn("Eicar-Test", str(context.exception))

    @override_settings(CLAMAV_HOST="clamav", CLAMAV_PORT=3310, CLAMAV_TIMEOUT=5)
    @patch("clamd.ClamdNetworkSocket")
    def test_scanner_failure_is_closed(self, client):
        client.return_value.instream.side_effect = OSError("unreachable")

        with self.assertRaises(UploadScanError):
            scan_bytes(b"anything")

    @override_settings(CLAMAV_HOST="clamav", CLAMAV_PORT=3310, CLAMAV_TIMEOUT=5)
    @patch("clamd.ClamdNetworkSocket")
    def test_empty_scanner_response_is_an_error(self, client):
        client.return_value.instream.return_value = {}

        with self.assertRaises(UploadScanError):
            scan_bytes(b"anything")
