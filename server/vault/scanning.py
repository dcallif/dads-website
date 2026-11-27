from io import BytesIO

from django.conf import settings


class UploadScanError(Exception):
    """The scanner is configured but could not complete a scan."""


class MalwareDetected(UploadScanError):
    def __init__(self, signature):
        self.signature = signature
        super().__init__(f"Malware detected: {signature}")


def scan_bytes(data):
    host = getattr(settings, "CLAMAV_HOST", "")
    if not host:
        return

    try:
        import clamd
    except ImportError as exc:
        raise UploadScanError("The malware scanner is not installed.") from exc

    client = clamd.ClamdNetworkSocket(
        host=host,
        port=settings.CLAMAV_PORT,
        timeout=settings.CLAMAV_TIMEOUT,
    )

    try:
        result = client.instream(BytesIO(data))
    except Exception as exc:
        raise UploadScanError("The malware scanner is unavailable.") from exc

    if not result:
        raise UploadScanError("The malware scanner returned no result.")

    for status, reason in result.values():
        if status == "FOUND":
            raise MalwareDetected(reason)
        if status != "OK":
            raise UploadScanError(f"The malware scanner reported an error: {reason}")
