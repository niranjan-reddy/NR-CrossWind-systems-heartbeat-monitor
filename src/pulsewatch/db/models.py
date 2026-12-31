"""Typed records shared by the persistence and monitoring layers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any


class MonitorType(StrEnum):
    HTTP = "http"
    TCP = "tcp"
    PROCESS = "process"
    DOCKER = "docker"
    HEARTBEAT = "heartbeat"


class MonitorStatus(StrEnum):
    UP = "UP"
    DOWN = "DOWN"
    LATE = "LATE"
    PAUSED = "PAUSED"


class ChannelType(StrEnum):
    WEBHOOK = "webhook"
    NTFY = "ntfy"
    DISCORD = "discord"
    SLACK = "slack"


def _as_datetime(value: str | datetime | None) -> datetime | None:
    if value is None or isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value)


@dataclass(frozen=True, slots=True)
class Monitor:
    id: int
    name: str
    monitor_type: MonitorType
    target: str
    interval_sec: int
    grace_sec: int
    expected_status: int | None
    status: MonitorStatus
    last_checked_at: datetime | None
    last_ping_at: datetime | None
    latency_ms: float | None
    consecutive_failures: int
    created_at: datetime
    expected_keyword: str | None = None
    http_method: str = "GET"

    @classmethod
    def from_row(cls, row: Any) -> Monitor:
        created_at = _as_datetime(row["created_at"])
        if created_at is None:
            raise ValueError("Monitor row is missing created_at")
        return cls(
            id=int(row["id"]),
            name=str(row["name"]),
            monitor_type=MonitorType(row["monitor_type"]),
            target=str(row["target"]),
            interval_sec=int(row["interval_sec"]),
            grace_sec=int(row["grace_sec"]),
            expected_status=(
                int(row["expected_status"])
                if row["expected_status"] is not None
                else None
            ),
            status=MonitorStatus(row["status"]),
            last_checked_at=_as_datetime(row["last_checked_at"]),
            last_ping_at=_as_datetime(row["last_ping_at"]),
            latency_ms=(
                float(row["latency_ms"]) if row["latency_ms"] is not None else None
            ),
            consecutive_failures=int(row["consecutive_failures"]),
            created_at=created_at,
            expected_keyword=row["expected_keyword"],
            http_method=str(row["http_method"]),
        )


@dataclass(frozen=True, slots=True)
class CheckLog:
    id: int
    monitor_id: int
    status: MonitorStatus
    latency_ms: float | None
    message: str
    checked_at: datetime

    @classmethod
    def from_row(cls, row: Any) -> CheckLog:
        checked_at = _as_datetime(row["checked_at"])
        if checked_at is None:
            raise ValueError("Check log row is missing checked_at")
        return cls(
            id=int(row["id"]),
            monitor_id=int(row["monitor_id"]),
            status=MonitorStatus(row["status"]),
            latency_ms=(
                float(row["latency_ms"]) if row["latency_ms"] is not None else None
            ),
            message=str(row["message"]),
            checked_at=checked_at,
        )


@dataclass(frozen=True, slots=True)
class AlertChannel:
    id: int
    name: str
    channel_type: ChannelType
    endpoint_url: str
    is_enabled: bool

    @classmethod
    def from_row(cls, row: Any) -> AlertChannel:
        return cls(
            id=int(row["id"]),
            name=str(row["name"]),
            channel_type=ChannelType(row["channel_type"]),
            endpoint_url=str(row["endpoint_url"]),
            is_enabled=bool(row["is_enabled"]),
        )