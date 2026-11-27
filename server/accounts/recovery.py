from django_otp.plugins.otp_static.models import StaticDevice, StaticToken

RECOVERY_CODE_COUNT = 10


def generate_recovery_codes(user):
    """Replace any existing recovery codes and return the new display strings."""
    StaticDevice.objects.filter(user=user).delete()
    device = StaticDevice.objects.create(user=user, name="Recovery codes", confirmed=True)

    codes = []
    for _ in range(RECOVERY_CODE_COUNT):
        raw = StaticToken.random_token()
        StaticToken.objects.create(device=device, token=raw)
        codes.append(f"{raw[:4]}-{raw[4:]}".upper())

    return codes


def recovery_code_count(user):
    return StaticToken.objects.filter(
        device__user=user,
        device__confirmed=True,
    ).count()
