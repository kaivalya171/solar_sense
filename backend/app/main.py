"""FastAPI application factory."""

from datetime import timedelta

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.agents.coordinator import SessionMemory
from app.agents.model import llm_available, make_model
from app.api import (
    routes_assumptions,
    routes_bill,
    routes_bill_extract,
    routes_chat,
    routes_events,
    routes_forecast,
    routes_health,
    routes_plans,
    routes_sim,
    routes_sites,
    routes_tariff,
)
from app.config import Settings, get_settings
from app.core.data.profile_store import (
    DynamoProfileStore,
    PostgresProfileStore,
    ProfileStore,
    SqliteProfileStore,
)
from app.core.data.sites import SiteRegistry
from app.core.data.weather_client import WeatherClient
from app.core.plans.monitor import Monitor
from app.core.plans.notifier import Notifier
from app.core.plans.store import PlanStore
from app.core.plans.store_dynamo import DynamoPlanStore
from app.core.plans.store_sqlite import PostgresPlanStore, SqlitePlanStore
from app.errors import install_error_handlers
from app.services import Services


def _default_profile_store(settings: Settings) -> ProfileStore:
    if settings.database_url:
        return PostgresProfileStore(settings.database_url)
    if settings.table_name:
        return DynamoProfileStore(settings.table_name, settings.aws_region)
    return SqliteProfileStore(settings.sqlite_path)


def _default_plan_store(settings: Settings) -> PlanStore:
    if settings.database_url:
        return PostgresPlanStore(settings.database_url)
    if settings.table_name:
        return DynamoPlanStore(settings.table_name, settings.aws_region)
    return SqlitePlanStore(str(settings.sqlite_path))


def create_app(*, profile_store: ProfileStore | None = None, plan_store: PlanStore | None = None) -> FastAPI:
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
    app.state.settings = settings
    app.state.model_factory = make_model
    app.state.llm_available = llm_available
    app.state.sessions = SessionMemory()
    app.state.registry = SiteRegistry(settings.data_dir, profile_store or _default_profile_store(settings))
    app.state.weather = WeatherClient(settings.live_data)
    app.state.services = Services(settings, app.state.registry, app.state.weather)
    app.state.shifted_energy = lambda _reg, site_id: app.state.services.shifted_energy(site_id)
    app.state.plan_store = plan_store or _default_plan_store(settings)
    app.state.notifier = Notifier(app.state.plan_store, settings.sns_topic_arn, settings.aws_region)
    app.state.on_approved = lambda plan: app.state.notifier.plan_approved(
        plan, app.state.registry.get_profile(plan.site_id).jobs, plan.created_at.now(plan.created_at.tzinfo))
    svc = app.state.services
    app.state.monitor = Monitor(app.state.plan_store, app.state.notifier,
                                plan_day_fn=lambda: svc.today + timedelta(days=1),
                                forecast_fn=lambda site_id: svc.forecast(site_id).hourly_kwh,
                                plan_input_fn=svc.plan_input)
    for router in _routers():
        app.include_router(router)
    return app


def _routers():
    return [routes_health.router, routes_assumptions.router, routes_sites.router, routes_tariff.router, routes_bill.router, routes_sim.router, routes_forecast.router, routes_plans.router, routes_events.router, routes_bill_extract.router, routes_chat.router]


app = create_app()
