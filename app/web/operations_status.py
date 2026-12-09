"""Operational health, cross-origin request checks, and support references."""

import logging
from collections import defaultdict
from threading import Lock
from functools import lru_cache
from time import perf_counter
from urllib.parse import urlsplit
from uuid import uuid4

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import APIRouter, Request
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.db.session import engine
from app.web.common import render

router = APIRouter()
logger = logging.getLogger("uvicorn.error")
_metrics_lock = Lock()
_metrics = defaultdict(lambda: {"count": 0, "duration_ms": 0, "errors": 0})


@lru_cache(maxsize=1)
def schema_head():
    return ScriptDirectory.from_config(Config("alembic.ini")).get_current_head()


@router.get("/ready", tags=["Health"])
def readiness():
    try:
        with engine.connect() as connection:
            current = (
                connection.execute(text("SELECT version_num FROM alembic_version"))
                .scalars()
                .all()
            )
        ready = current == [schema_head()]
    except SQLAlchemyError:
        ready = False
    return JSONResponse(
        {"status": "ready" if ready else "unavailable"},
        status_code=200 if ready else 503,
    )


@router.get("/support", include_in_schema=False)
def support(request: Request):
    return render(
        request,
        "support.html",
        "پشتیبانی حساب‌یار",
        support_email=settings.support_email,
        request_id=request.state.request_id,
    )


def origin_of(value):
    try:
        url = urlsplit(value)
        return (
            url.scheme.lower(),
            url.hostname,
            url.port or (443 if url.scheme == "https" else 80),
        )
    except ValueError:
        return None


def acceptable_source(request):
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return True
    is_api = request.url.path.startswith("/api/")
    if is_api and request.headers.get("authorization", "").lower().startswith(
        "bearer "
    ):
        return True
    origin = request.headers.get("origin") or request.headers.get("referer")
    if origin == "null" and not is_api and request.url.path == "/reset-password":
        return True  # The reset form has its own validated CSRF token.
    if not origin:
        return not (
            settings.production
            and is_api
            and request.cookies.get(settings.auth_cookie_name)
        )
    allowed = {origin_of(settings.public_origin)}
    if not settings.production:
        allowed.add(origin_of(str(request.base_url)))
        if request.url.hostname in {"localhost", "127.0.0.1"}:
            allowed.update(
                ("http", host, port)
                for host in ("localhost", "127.0.0.1")
                for port in (3000, 8000)
            )
    return origin_of(origin) in allowed


async def observe(request, call_next):
    request_id = uuid4().hex[:16]
    request.state.request_id = request_id
    started = perf_counter()
    if not acceptable_source(request):
        response = JSONResponse({"detail": "مبدأ درخواست معتبر نیست."}, status_code=403)
    else:
        try:
            response = await call_next(request)
        except Exception as error:
            logger.error(
                "request_failed id=%s method=%s exception=%s",
                request_id,
                request.method,
                type(error).__name__,
            )
            if request.url.path.startswith("/api/"):
                response = JSONResponse(
                    {"detail": "خطای سرویس", "request_id": request_id}, status_code=500
                )
            else:
                response = HTMLResponse(
                    "<!doctype html><html lang='fa' dir='rtl'><meta charset='utf-8'>"
                    "<meta name='viewport' content='width=device-width, initial-scale=1'>"
                    "<link rel='stylesheet' href='/static/workspace.css'><link rel='stylesheet' href='/static/brand.css'>"
                    "<title>خطای سرویس | حساب‌یار</title><body><main class='panel narrow recovery-panel'>"
                    "<h1>درخواست انجام نشد</h1><p>دوباره تلاش کنید. اگر خطا تکرار شد، این کد را به پشتیبانی بدهید.</p>"
                    f"<p>کد پیگیری <bdi>{request_id}</bdi></p><a href='/support'>راهنمای پشتیبانی</a></main></body></html>",
                    status_code=500,
                )
    elapsed = round((perf_counter() - started) * 1000)
    route = request.scope.get("route")
    route_pattern = getattr(route, "path", "unmatched")
    method = request.method
    with _metrics_lock:
        metric = _metrics[(method, route_pattern, str(response.status_code // 100) + "xx")]
        metric["count"] += 1
        metric["duration_ms"] += elapsed
        metric["errors"] += int(response.status_code >= 500)
    if response.status_code >= 500 or elapsed >= 2500:
        logger.warning(
            "request_status id=%s method=%s route=%s status=%s duration_ms=%s",
            request_id, method, route_pattern, response.status_code, elapsed,
        )
    else:
        logger.info(
            "request_complete id=%s method=%s route=%s status=%s duration_ms=%s",
            request_id, method, route_pattern, response.status_code, elapsed,
        )
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if settings.production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Referrer-Policy"] = (
        "no-referrer" if request.url.path == "/reset-password" else "same-origin"
    )
    response.headers["Content-Security-Policy"] = (
        "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    )
    if not request.url.path.startswith("/static/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


def wants_html(request):
    return not request.url.path.startswith(
        "/api/"
    ) and "text/html" in request.headers.get("accept", "")


def problem_page(request, status, message):
    return render(
        request,
        "problem.html",
        "بررسی درخواست",
        status_code=status,
        message=message,
        request_id=request.state.request_id,
    )


async def handled_http_problem(request, exc: StarletteHTTPException):
    if not wants_html(request):
        return await http_exception_handler(request, exc)
    message = (
        exc.detail if isinstance(exc.detail, str) else "اطلاعات فرم را بررسی کنید."
    )
    return problem_page(request, exc.status_code, message)


async def handled_validation_problem(request, exc):
    if not wants_html(request):
        return await request_validation_exception_handler(request, exc)
    return problem_page(
        request,
        422,
        "نشانی یا یکی از مقادیر فرم معتبر نیست. از منوی سامانه مسیر درست را باز کنید.",
    )


@router.get("/metrics", include_in_schema=False)
def metrics():
    """Low-cardinality process metrics; disabled unless explicitly enabled."""
    from fastapi import HTTPException
    from fastapi.responses import PlainTextResponse
    if not settings.metrics_enabled:
        raise HTTPException(status_code=404, detail="Not found")
    lines = [
        "# HELP hesabyar_http_requests_total Total HTTP requests by route and status class.",
        "# TYPE hesabyar_http_requests_total counter",
        "# HELP hesabyar_http_request_duration_ms_total Cumulative request duration in milliseconds.",
        "# TYPE hesabyar_http_request_duration_ms_total counter",
        "# HELP hesabyar_http_errors_total HTTP 5xx responses.",
        "# TYPE hesabyar_http_errors_total counter",
    ]
    with _metrics_lock:
        snapshot = list(_metrics.items())
    for (method, route, status), values in snapshot:
        # Route templates, not raw paths, prevent ID/cardinality leakage.
        labels = f'method="{method}",route="{route}",status="{status}"'
        lines.append(f"hesabyar_http_requests_total{{{labels}}} {values['count']}")
        lines.append(f"hesabyar_http_request_duration_ms_total{{{labels}}} {values['duration_ms']}")
        lines.append(f"hesabyar_http_errors_total{{{labels}}} {values['errors']}")
    return PlainTextResponse("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")
