import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware

log = logging.getLogger("skillgap.request")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Adds a request id and logs method/path/status/latency only — never bodies, headers or tokens."""

    async def dispatch(self, request, call_next):
        rid = request.headers.get("x-request-id") or f"req-{uuid.uuid4().hex[:12]}"
        request.state.request_id = rid
        start = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        log.info("%s %s -> %s %.0fms id=%s", request.method, request.url.path, response.status_code, (time.perf_counter() - start) * 1000, rid)
        return response
