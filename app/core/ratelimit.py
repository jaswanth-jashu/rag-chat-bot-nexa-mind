import time
import threading
from collections import defaultdict, deque
from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.config import get_settings


class SlidingWindowLimiter:
    """Small in-memory per-key limiter (single-process). Use Redis for multi-instance."""

    def __init__(self):
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window: float = 60.0) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > window:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True


limiter = SlidingWindowLimiter()


def _bucket(path: str):
    if path.startswith("/api/v1/auth/"):
        return "auth"
    if path in ("/chat",) or path.startswith("/api/v1/chat"):
        return "chat"
    return None


async def rate_limit_middleware(request: Request, call_next):
    settings = get_settings()
    if settings.TESTING or request.method == "OPTIONS":
        return await call_next(request)
    bucket = _bucket(request.url.path)
    if bucket:
        limit = settings.RATE_LIMIT_AUTH_PER_MIN if bucket == "auth" else settings.RATE_LIMIT_CHAT_PER_MIN
        fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        ip = fwd or (request.client.host if request.client else "unknown")
        if not limiter.allow(f"{bucket}:{ip}", limit):
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please slow down."},
                headers={"Retry-After": "60"},
            )
    return await call_next(request)
