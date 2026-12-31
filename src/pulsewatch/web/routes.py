"""Dashboard and cron heartbeat HTTP routes."""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from pulsewatch.db.models import MonitorStatus

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request) -> HTMLResponse:
    monitors = await asyncio.to_thread(request.app.state.repository.list_monitors)
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"monitors": monitors},
    )


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.api_route("/ping/{slug}", methods=["GET", "POST"])
async def heartbeat_ping(slug: str, request: Request) -> dict[str, str | int]:
    monitor, previous, current = await asyncio.to_thread(
        request.app.state.repository.record_heartbeat_ping, slug
    )
    if monitor is None:
        raise HTTPException(status_code=404, detail="Heartbeat monitor not found")
    if current == MonitorStatus.PAUSED:
        raise HTTPException(status_code=409, detail="Heartbeat monitor is paused")
    if previous == MonitorStatus.DOWN and current == MonitorStatus.UP:
        await request.app.state.alerter.alert_transition(monitor, previous, current)
    return {"status": "ok", "monitor_id": monitor.id}