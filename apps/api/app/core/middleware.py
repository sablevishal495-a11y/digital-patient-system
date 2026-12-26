"""Request ID, safe logging, security headers and the origin check for every request."""

import json
import logging
import sys
import time
import traceback
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import get_settings
from app.core.errors import error_response

log = logging.getLogger("dprs")

SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    log.handlers = [handler]
    log.setLevel(logging.INFO)
    log.propagate = False


def log_event(event: str, **fields: object) -> None:
    """Pass only technical values. Never names, phone numbers, addresses or medical data."""
    log.info(json.dumps({"event": event, "time": round(time.time(), 3), **fields}))


def _where_it_failed(exc: Exception) -> list[str]:
    """File and line only. The error's own text could contain patient data."""
    return [f"{f.filename}:{f.lineno}" for f in traceback.extract_tb(exc.__traceback__)[-4:]]


def is_trusted_origin(headers: Headers) -> bool:
    origin = headers.get("origin")
    if origin is not None:
        return origin == get_settings().app_origin
    return headers.get("sec-fetch-site") == "same-origin"


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        started = time.perf_counter()
        status = 0

        async def send_with_headers(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                for name, value in SECURITY_HEADERS.items():
                    headers.setdefault(name, value)
            await send(message)

        try:
            if scope["method"] not in SAFE_METHODS and not is_trusted_origin(Headers(scope=scope)):
                response = error_response("untrusted_origin", request_id)
                await response(scope, receive, send_with_headers)
            else:
                await self.app(scope, receive, send_with_headers)
        except Exception as exc:
            log_event(
                "unhandled_error",
                request_id=request_id,
                error=type(exc).__name__,
                where=_where_it_failed(exc),
            )
            if status:
                raise
            await error_response("server_error", request_id)(scope, receive, send_with_headers)
        finally:
            route = scope.get("route")
            log_event(
                "request",
                request_id=request_id,
                method=scope["method"],
                # The pattern, such as /patients/{id}. The real address is never logged.
                route=getattr(route, "path", "unmatched"),
                status=status,
                ms=round((time.perf_counter() - started) * 1000, 1),
            )
