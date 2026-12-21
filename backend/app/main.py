"""FastAPI application factory."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import routes_assumptions, routes_health
from app.config import get_settings
from app.errors import install_error_handlers


def create_app() -> FastAPI:
    get_settings.cache_clear()
    settings = get_settings()
    app = FastAPI(title="SolarSense API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    install_error_handlers(app)
    for router in _routers():
        app.include_router(router)
    return app


def _routers():
    return [routes_health.router, routes_assumptions.router]


app = create_app()
