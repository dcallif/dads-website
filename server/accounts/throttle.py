import hashlib

from django.core.cache import cache

THROTTLE_MESSAGE = "Too many attempts. Please wait a few minutes and try again."


def _cache_key(prefix, request, identifier=""):
    ip = request.META.get("REMOTE_ADDR", "unknown")
    raw = f"{prefix}:{ip}:{identifier}".encode()
    return f"auth-throttle:{hashlib.sha256(raw).hexdigest()}"


def is_rate_limited(request, prefix, limit, window, identifier=""):
    key = _cache_key(prefix, request, identifier)
    count = cache.get(key, 0)
    if count >= limit:
        return True
    cache.set(key, count + 1, window)
    return False


def clear_rate_limit(request, prefix, identifier=""):
    cache.delete(_cache_key(prefix, request, identifier))
