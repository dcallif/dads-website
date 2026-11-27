import contextvars
import logging
import uuid

request_id_context = contextvars.ContextVar("request_id", default="-")


class RequestIDMiddleware:
    """Attach a request ID to the request, response, and log records."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = request.headers.get("X-Request-ID", "").strip()
        request_id = incoming[:64] if incoming else uuid.uuid4().hex
        token = request_id_context.set(request_id)
        request.request_id = request_id

        try:
            response = self.get_response(request)
        finally:
            request_id_context.reset(token)

        response["X-Request-ID"] = request_id
        return response


class RequestIDFilter(logging.Filter):
    def filter(self, record):
        request = getattr(record, "request", None)
        record.request_id = getattr(request, "request_id", None) or request_id_context.get()
        return True
