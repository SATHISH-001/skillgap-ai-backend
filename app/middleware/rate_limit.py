import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import settings
from app.core.exceptions import AppError

_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(name: str, limit: int, window: int = 60):
    """In-memory sliding window per client IP. Use Redis for multi-process deployments."""
    def dep(request: Request):
        if not settings.RATE_LIMIT_ENABLED:
            return
        key = f"{name}:{request.client.host if request.client else 'unknown'}"
        now, q = time.monotonic(), _hits[key]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            raise AppError("RATE_LIMITED", "Too many attempts. Wait a minute and try again.", 429)
        q.append(now)
    return dep
