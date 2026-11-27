from django.core import signing

SALT = "vault-release-access"


def make_access_token(release_request):
    return signing.dumps(
        {
            "request": release_request.pk,
            "person": release_request.designated_person_id,
            "email": release_request.requester_email,
        },
        salt=SALT,
        compress=True,
    )


def read_access_token(token, max_age):
    return signing.loads(token, salt=SALT, max_age=max_age)
