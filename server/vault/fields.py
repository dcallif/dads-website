from django.db import models

from .crypto import decrypt_bytes, encrypt_bytes


class EncryptedTextField(models.TextField):
    """Text that is encrypted before it reaches the database."""

    description = "Text encrypted at rest with Fernet"

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value is None:
            return None
        return encrypt_bytes(str(value).encode()).decode()

    def from_db_value(self, value, expression, connection):
        if value is None:
            return None
        return decrypt_bytes(value.encode()).decode()
