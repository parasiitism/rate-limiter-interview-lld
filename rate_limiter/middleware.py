import time
from collections.abc import Iterable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from rate_limiter.limiter import RateLimiter
from rate_limiter.models import RequestContext


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        limiter: RateLimiter,
        exempt_paths: Iterable[str] | None = None,
    ) -> None:
        super().__init__(app)
        self._limiter = limiter
        self._exempt_paths = set(exempt_paths or ())

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.url.path in self._exempt_paths:
            return await call_next(request)

        context = RequestContext(
            endpoint=request.url.path,
            timestamp=time.time(),
            user_id=request.headers.get("X-User-Id", "anonymous"),
            client_ip=request.client.host if request.client else None,
        )

        try:
            decision = self._limiter.is_allowed(context)
        except NotImplementedError as exc:
            return JSONResponse(
                status_code=501,
                content={
                    "error": "algorithm_not_implemented",
                    "detail": str(exc),
                },
            )

        if decision.allowed:
            return await call_next(request)

        headers = {}
        if decision.retry_after_seconds is not None:
            headers["Retry-After"] = str(decision.retry_after_seconds)

        return JSONResponse(
            status_code=429,
            headers=headers,
            content={
                "error": "too_many_requests",
                "rule": decision.rule_name,
                "reason": decision.reason,
            },
        )

