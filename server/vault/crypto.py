from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings


def _keys():
    keys = [settings.FIELD_ENCRYPTION_KEY]
    keys.extend(getattr(settings, "FIELD_ENCRYPTION_OLD_KEYS", []) or [])
    return keys


def _validated_keys():
    validated = []
    for key in _keys():
        if isinstance(key, str):
            key = key.encode()
        try:
            validated.append(Fernet(key))
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "FIELD_ENCRYPTION_KEY and FIELD_ENCRYPTION_OLD_KEYS must contain valid "
                "Fernet keys. Generate one with: "
                "python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
            ) from exc
    return validated


def get_fernet():
    return _validated_keys()[0]


def get_multi_fernet():
    return MultiFernet(_validated_keys())


def encrypt_bytes(data):
    return get_fernet().encrypt(data)


def decrypt_bytes(token):
    return get_multi_fernet().decrypt(token)
