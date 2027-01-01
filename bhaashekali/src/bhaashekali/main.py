"""App factory and runner. The server listens on loopback unless exposure was opted into."""

import logging

import uvicorn
from fastapi import FastAPI

from bhaashekali.api.errors import install_error_handlers
from bhaashekali.api.health import health_router
from bhaashekali.auth import Auth, AuthMiddleware, hash_password
from bhaashekali.bootstrap import Services, build_services
from bhaashekali.config import LOOPBACK_HOSTS, Settings


def create_app(settings: Settings | None = None, services: Services | None = None) -> FastAPI:
    settings = settings or Settings()
    services = services or build_services(settings)
    # No public API documentation pages: this is a private household app.
    app = FastAPI(title="BhaasheKali", docs_url=None, redoc_url=None, openapi_url=None)
    install_error_handlers(app)
    app.include_router(health_router(services.health))
    app.state.services = services
    if settings.login_enabled:
        stored = (
            settings.auth_password_hash.get_secret_value()
            if settings.auth_password_hash is not None
            else hash_password(settings.auth_password.get_secret_value())  # type: ignore[union-attr]
        )
        auth = Auth(
            stored,
            settings.data_dir / "session.key",
            secure_cookie=settings.server.host not in LOOPBACK_HOSTS,
        )
        app.add_middleware(AuthMiddleware, auth=auth)
    from bhaashekali.ui.gradio_app import mount_ui

    return mount_ui(app, services)


def run() -> None:
    settings = Settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    uvicorn.run(
        create_app(settings),
        host=settings.server.host,
        port=settings.server.port,
        proxy_headers=settings.server.trust_proxy,
        forwarded_allow_ips="*" if settings.server.trust_proxy else None,
    )
