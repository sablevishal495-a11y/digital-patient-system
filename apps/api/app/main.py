from fastapi import FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse

from app.core.access import access_rules, public
from app.core.config import get_settings
from app.core.errors import ErrorBody, install_error_handlers
from app.core.middleware import RequestContextMiddleware, configure_logging
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.dashboards.router import router as dashboards_router
from app.modules.system.router import router as system_router

PREFIX = "/api/v1"


def _add_docs_page(app: FastAPI) -> None:
    """Interactive API docs, for development only. The page loads its script from a CDN, so it
    gets its own, looser content policy."""

    @app.get(f"{PREFIX}/docs", include_in_schema=False, dependencies=[public])
    def docs() -> HTMLResponse:
        page = get_swagger_ui_html(openapi_url=f"{PREFIX}/openapi.json", title=app.title)
        page.headers["Content-Security-Policy"] = (
            "default-src 'none'; connect-src 'self'; img-src data: https://fastapi.tiangolo.com; "
            "script-src 'unsafe-inline' https://cdn.jsdelivr.net; "
            "style-src 'unsafe-inline' https://cdn.jsdelivr.net; frame-ancestors 'none'"
        )
        return page


def create_app() -> FastAPI:
    configure_logging()
    show_docs = get_settings().app_env == "development" and not get_settings().pilot_mode
    app = FastAPI(
        title="Digital Patient Record System",
        version="0.1.0",
        openapi_url=f"{PREFIX}/openapi.json" if show_docs else None,
        docs_url=None,
        redoc_url=None,
        responses={"4XX": {"model": ErrorBody}, "5XX": {"model": ErrorBody}},
    )
    for router in (system_router, auth_router, dashboards_router, audit_router):
        app.include_router(router, prefix=PREFIX)
    if show_docs:
        _add_docs_page(app)
    install_error_handlers(app)
    app.add_middleware(RequestContextMiddleware)
    access_rules(app.routes)  # stops the start-up if any endpoint has no access rule
    return app


app = create_app()
