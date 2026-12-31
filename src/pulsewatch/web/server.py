"""FastAPI application factory and scheduler lifecycle."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from pulsewatch.config import Settings
from pulsewatch.db.database import Database
from pulsewatch.db.repository import Repository
from pulsewatch.engine.alerter import Alerter
from pulsewatch.engine.scheduler import Scheduler
from pulsewatch.web.routes import router


def create_app(
    settings: Settings | None = None,
    *,
    repository: Repository | None = None,
    scheduler: Scheduler | None = None,
    alerter: Alerter | None = None,
) -> FastAPI:
    app_settings = settings or Settings.from_environment()
    repo = repository or Repository(Database(app_settings.database_path))
    alert_dispatcher = alerter or Alerter(repo)
    monitor_scheduler = scheduler or Scheduler(repo, alerter=alert_dispatcher)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await monitor_scheduler.start()
        try:
            yield
        finally:
            await monitor_scheduler.stop()

    app = FastAPI(title="PulseWatch", version="0.1.0", lifespan=lifespan)
    app.state.settings = app_settings
    app.state.repository = repo
    app.state.scheduler = monitor_scheduler
    app.state.alerter = alert_dispatcher
    app.include_router(router)
    return app