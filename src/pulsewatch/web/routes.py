"""Dashboard and cron heartbeat HTTP routes."""

from __future__ import annotations

import asyncio
<<<<<<< HEAD
import shlex
import sqlite3
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from pulsewatch.db.models import (
    AlertChannel,
    ChannelType,
    CheckLog,
    Monitor,
    MonitorStatus,
    MonitorType,
)
=======
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from pulsewatch.db.models import MonitorStatus
>>>>>>> origin/main

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


<<<<<<< HEAD
class MonitorCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    monitor_type: MonitorType
    target: str | None = Field(default=None, max_length=1024)
    interval_sec: int = Field(default=60, gt=0, le=31_536_000)
    grace_sec: int = Field(default=0, ge=0, le=31_536_000)
    expected_status: int | None = Field(default=None, ge=100, le=599)
    expected_keyword: str | None = Field(default=None, max_length=500)
    http_method: Literal["GET", "HEAD"] = "GET"

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name cannot be blank")
        return value

    @field_validator("target")
    @classmethod
    def clean_target(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class MonitorUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    monitor_type: MonitorType | None = None
    target: str | None = Field(default=None, max_length=1024)
    interval_sec: int | None = Field(default=None, gt=0, le=31_536_000)
    grace_sec: int | None = Field(default=None, ge=0, le=31_536_000)
    expected_status: int | None = Field(default=None, ge=100, le=599)
    expected_keyword: str | None = Field(default=None, max_length=500)
    http_method: Literal["GET", "HEAD"] | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("name cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("name cannot be blank")
        return value

    @field_validator("target")
    @classmethod
    def clean_target(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("target cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("target cannot be blank")
        return value

    @model_validator(mode="after")
    def reject_null_non_nullable_fields(self) -> MonitorUpdate:
        for field in ("monitor_type", "interval_sec", "grace_sec", "http_method"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class AlertCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    channel_type: ChannelType
    endpoint_url: str = Field(min_length=1, max_length=2048)
    is_enabled: bool = True

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name cannot be blank")
        return value

    @field_validator("endpoint_url")
    @classmethod
    def validate_endpoint(cls, value: str) -> str:
        value = value.strip()
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("endpoint_url must be an absolute HTTP or HTTPS URL")
        return value


def _monitor_payload(monitor: Monitor) -> dict[str, Any]:
    return {
        "id": monitor.id,
        "name": monitor.name,
        "monitor_type": monitor.monitor_type.value,
        "target": monitor.target,
        "interval_sec": monitor.interval_sec,
        "grace_sec": monitor.grace_sec,
        "expected_status": monitor.expected_status,
        "expected_keyword": monitor.expected_keyword,
        "http_method": monitor.http_method,
        "status": monitor.status.value,
        "last_checked_at": (
            monitor.last_checked_at.isoformat() if monitor.last_checked_at else None
        ),
        "last_ping_at": monitor.last_ping_at.isoformat() if monitor.last_ping_at else None,
        "latency_ms": monitor.latency_ms,
        "consecutive_failures": monitor.consecutive_failures,
        "created_at": monitor.created_at.isoformat(),
    }


def _channel_payload(channel: AlertChannel) -> dict[str, Any]:
    return {
        "id": channel.id,
        "name": channel.name,
        "channel_type": channel.channel_type.value,
        "endpoint_url": channel.endpoint_url,
        "is_enabled": channel.is_enabled,
    }


async def _dashboard_context(request: Request) -> dict[str, Any]:
    repository = request.app.state.repository
    monitors, stats = await asyncio.to_thread(repository.dashboard_data)
    channels = await asyncio.to_thread(repository.list_alert_channels)
    monitor_cards: list[dict[str, Any]] = []
    for monitor in monitors:
        monitor_stats = stats[monitor.id]
        history = monitor_stats["history"]
        latencies = [item.latency_ms for item in history if item.latency_ms is not None]
        max_latency = max(latencies, default=0.0)
        bars = [
            {
                "status": item.status.value,
                "height": max(12, min(100, int(item.latency_ms / max_latency * 100)))
                if item.latency_ms is not None and max_latency
                else 20,
                "latency": item.latency_ms,
                "checked_at": item.checked_at.isoformat(),
            }
            for item in history
        ]
        heartbeat_url = f"{str(request.base_url).rstrip('/')}/ping/{monitor.target}"
        uptime_percent = monitor_stats["uptime_percent"]
        monitor_cards.append(
            {
                "monitor": monitor,
                "category": (
                    "heartbeat"
                    if monitor.monitor_type == MonitorType.HEARTBEAT
                    else "web"
                    if monitor.monitor_type in {MonitorType.HTTP, MonitorType.TCP}
                    else "local"
                ),
                "heartbeat_url": heartbeat_url,
                "curl_command": f"curl -fsS {shlex.quote(heartbeat_url)}",
                "uptime_text": f"{uptime_percent:.1f}%" if uptime_percent is not None else "—",
                "bars": bars,
            }
        )
    operational = sum(monitor.status == MonitorStatus.UP for monitor in monitors)
    down_late = sum(
        monitor.status in {MonitorStatus.DOWN, MonitorStatus.LATE} for monitor in monitors
    )
    latencies = [monitor.latency_ms for monitor in monitors if monitor.latency_ms is not None]
    average_latency = sum(latencies) / len(latencies) if latencies else None
    return {
        "request": request,
        "monitor_cards": monitor_cards,
        "total_monitors": len(monitors),
        "operational": operational,
        "down_late": down_late,
        "average_latency": average_latency,
        "channels": channels,
        "monitor_payloads": [_monitor_payload(monitor) for monitor in monitors],
    }


@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request) -> HTMLResponse:
    context = await _dashboard_context(request)
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context=context,
    )


@router.get("/partials/monitors", response_class=HTMLResponse)
async def monitors_partial(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="partials/monitors.html",
        context=await _dashboard_context(request),
=======
@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request) -> HTMLResponse:
    monitors = await asyncio.to_thread(request.app.state.repository.list_monitors)
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"monitors": monitors},
>>>>>>> origin/main
    )


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.api_route("/ping/{slug}", methods=["GET", "POST"])
<<<<<<< HEAD
async def heartbeat_ping(
    slug: str, request: Request, status: str | None = None
) -> dict[str, str | int]:
    del status  # Optional caller metadata; receiving a ping always confirms the job is UP.
=======
async def heartbeat_ping(slug: str, request: Request) -> dict[str, str | int]:
>>>>>>> origin/main
    monitor, previous, current = await asyncio.to_thread(
        request.app.state.repository.record_heartbeat_ping, slug
    )
    if monitor is None:
        raise HTTPException(status_code=404, detail="Heartbeat monitor not found")
    if current == MonitorStatus.PAUSED:
        raise HTTPException(status_code=409, detail="Heartbeat monitor is paused")
    if previous == MonitorStatus.DOWN and current == MonitorStatus.UP:
        await request.app.state.alerter.alert_transition(monitor, previous, current)
<<<<<<< HEAD
    return {"status": "ok", "monitor_id": monitor.id}


@router.post("/api/monitors", status_code=status.HTTP_201_CREATED)
async def create_monitor(payload: MonitorCreate, request: Request) -> dict[str, Any]:
    try:
        monitor = await asyncio.to_thread(
            request.app.state.repository.create_monitor, **payload.model_dump()
        )
    except sqlite3.IntegrityError as error:
        raise HTTPException(status_code=409, detail="A monitor with this target already exists") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return _monitor_payload(monitor)


@router.put("/api/monitors/{monitor_id}")
async def update_monitor(
    monitor_id: int, payload: MonitorUpdate, request: Request
) -> dict[str, Any]:
    try:
        monitor = await asyncio.to_thread(
            request.app.state.repository.update_monitor,
            monitor_id,
            payload.model_dump(exclude_unset=True),
        )
    except sqlite3.IntegrityError as error:
        raise HTTPException(status_code=409, detail="A monitor with this target already exists") from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if monitor is None:
        raise HTTPException(status_code=404, detail="Monitor not found")
    return _monitor_payload(monitor)


@router.delete("/api/monitors/{monitor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_monitor(monitor_id: int, request: Request) -> Response:
    deleted = await asyncio.to_thread(request.app.state.repository.delete_monitor, monitor_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Monitor not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/api/monitors/{monitor_id}/pause")
async def toggle_monitor_pause(monitor_id: int, request: Request) -> dict[str, Any]:
    monitor, paused, _previous, _current = await asyncio.to_thread(
        request.app.state.repository.toggle_monitor_pause, monitor_id
    )
    if monitor is None:
        raise HTTPException(status_code=404, detail="Monitor not found")
    return {"monitor": _monitor_payload(monitor), "paused": paused}


@router.post("/api/alerts", status_code=status.HTTP_201_CREATED)
async def create_alert(payload: AlertCreate, request: Request) -> dict[str, Any]:
    try:
        channel = await asyncio.to_thread(
            request.app.state.repository.add_alert_channel,
            payload.name,
            payload.channel_type,
            payload.endpoint_url,
            is_enabled=payload.is_enabled,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return _channel_payload(channel)


@router.post("/api/alerts/{channel_id}/test")
async def test_alert(channel_id: int, request: Request) -> Response:
    channel = await asyncio.to_thread(
        request.app.state.repository.get_alert_channel, channel_id
    )
    if channel is None:
        raise HTTPException(status_code=404, detail="Alert channel not found")
    succeeded = await request.app.state.alerter.test_channel(channel)
    if not succeeded:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"success": False, "detail": "The alert endpoint did not accept the test notification"},
        )
    return JSONResponse(content={"success": True, "detail": "Test notification delivered"})
=======
    return {"status": "ok", "monitor_id": monitor.id}
>>>>>>> origin/main
