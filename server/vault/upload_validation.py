from pathlib import Path

from django.core.exceptions import ValidationError

KIND_BY_EXTENSION = {
    ".pdf": "pdf",
    ".png": "png",
    ".jpg": "jpeg",
    ".jpeg": "jpeg",
    ".webp": "webp",
    ".txt": "text",
}


def detect_file_kind(upload):
    upload.seek(0)
    head = upload.read(32)
    upload.seek(0)

    if not head:
        return None
    if head.startswith(b"%PDF-"):
        return "pdf"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return "webp"

    if b"\x00" in head:
        return None

    upload.seek(0)
    sample = upload.read(4096)
    upload.seek(0)
    try:
        sample.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return "text"


def validate_upload(upload, allowed_extensions):
    name = Path(upload.name).name
    extension = Path(name).suffix.lower()

    if extension not in allowed_extensions:
        raise ValidationError("That file type is not allowed.")

    expected = KIND_BY_EXTENSION.get(extension)
    detected = detect_file_kind(upload)

    if detected is None:
        raise ValidationError("The file contents could not be identified.")
    if expected != detected:
        raise ValidationError("The file contents do not match the file extension.")
