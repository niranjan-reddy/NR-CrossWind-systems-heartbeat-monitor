"""Persistence operations and atomic monitor state transitions."""

from __future__ import annotations

import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

from pulsewatch.db.database import Database
from pulsewatch.db.models import (
    AlertChannel,
    ChannelType,
    CheckLog,
    Monitor,
    MonitorStatus,
    MonitorType,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _timestamp(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds")


class Repository:
    """Expose typed CRUD and state-transition operations for the database."""

    def __init__(self, database: Database) -> None:
        self.database = database
        self.cleanup_old_logs()

    def create_monitor(
        self,
        name: str,
        monitor_type: MonitorType | str,
        target: str | None = None,
        *,
        interval_sec: int = 60,
        grace_sec: int = 0,
        expected_status: int | None = None,
        expected_keyword: str | None = None,
        http_method: str = "GET",
        created_at: datetime | None = None,
    ) -> Monitor:
        kind = MonitorType(monitor_type)
        if interval_sec <= 0:
            raise ValueError("interval_sec must be greater than zero")
        if grace_sec < 0:
            raise ValueError("grace_sec cannot be negative")
        if http_method.upper() not in {"GET", "HEAD"}:
            raise ValueError("http_method must be GET or HEAD")
        if kind == MonitorType.HEARTBEAT and not target:
            target = secrets.token_urlsafe(12)
        if not target:
            raise ValueError("target is required")

        created = created_at or utc_now()
        with self.database.connection(write=True) as connection:
            cursor = connection.execute(
                """INSERT INTO monitors
                   (name, monitor_type, target, interval_sec, grace_sec,
                    expected_status, created_at, expected_keyword, http_method)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    name,
                    kind.value,
                    target,
                    interval_sec,
                    grace_sec,
                    expected_status,
                    _timestamp(created),
                    expected_keyword,
                    http_method.upper(),
                ),
            )
            monitor_id = cursor.lastrowid
        monitor = self.get_monitor(int(monitor_id))
        if monitor is None:
            raise RuntimeError("Monitor was not persisted")
        return monitor

    def get_monitor(self, monitor_id: int) -> Monitor | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM monitors WHERE id = ?", (monitor_id,)
            ).fetchone()
        return Monitor.from_row(row) if row is not None else None

    def get_monitor_by_target(self, target: str) -> Monitor | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM monitors WHERE target = ?", (target,)
            ).fetchone()
        return Monitor.from_row(row) if row is not None else None

    def list_monitors(self) -> list[Monitor]:
        with self.database.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM monitors ORDER BY created_at, id"
            ).fetchall()
        return [Monitor.from_row(row) for row in rows]

    def set_monitor_status(
        self, monitor_id: int, status: MonitorStatus | str
    ) -> Monitor | None:
        new_status = MonitorStatus(status)
        with self.database.connection(write=True) as connection:
            connection.execute(
                "UPDATE monitors SET status = ? WHERE id = ?",
                (new_status.value, monitor_id),
            )
            row = connection.execute(
                "SELECT * FROM monitors WHERE id = ?", (monitor_id,)
            ).fetchone()
        return Monitor.from_row(row) if row is not None else None

    def record_check(
        self,
        monitor_id: int,
        status: MonitorStatus | str,
        latency_ms: float | None,
        message: str,
        checked_at: datetime | None = None,
    ) -> tuple[Monitor | None, MonitorStatus | None, MonitorStatus | None]:
        new_status = MonitorStatus(status)
        checked = _timestamp(checked_at or utc_now())
        with self.database.connection(write=True) as connection:
            row = connection.execute(
                "SELECT * FROM monitors WHERE id = ?", (monitor_id,)
            ).fetchone()
            if row is None:
                return None, None, None
            previous = MonitorStatus(row["status"])
            if previous == MonitorStatus.PAUSED:
                return Monitor.from_row(row), previous, previous
            failures = 0 if new_status == MonitorStatus.UP else int(row["consecutive_failures"]) + 1
            connection.execute(
                """UPDATE monitors SET status = ?, last_checked_at = ?, latency_ms = ?,
                   consecutive_failures = ? WHERE id = ?""",
                (new_status.value, checked, latency_ms, failures, monitor_id),
            )
            connection.execute(
                """INSERT INTO check_logs (monitor_id, status, latency_ms, message, checked_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (monitor_id, new_status.value, latency_ms, message, checked),
            )
            updated = connection.execute(
                "SELECT * FROM monitors WHERE id = ?", (monitor_id,)
            ).fetchone()
            self._cleanup_logs(connection, utc_now())
        return Monitor.from_row(updated), previous, new_status

    def add_alert_channel(
        self,
        name: str,
        channel_type: ChannelType | str,
        endpoint_url: str,
        *,
        is_enabled: bool = True,
    ) -> AlertChannel:
        kind = ChannelType(channel_type)
        with self.database.connection(write=True) as connection:
            cursor = connection.execute(
                """INSERT INTO alert_channels (name, channel_type, endpoint_url, is_enabled)
                   VALUES (?, ?, ?, ?)""",
                (name, kind.value, endpoint_url, int(is_enabled)),
            )
            channel_id = cursor.lastrowid
        channel = self.get_alert_channel(int(channel_id))
        if channel is None:
            raise RuntimeError("Alert channel was not persisted")
        return channel

    def get_alert_channel(self, channel_id: int) -> AlertChannel | None:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM alert_channels WHERE id = ?", (channel_id,)
            ).fetchone()
        return AlertChannel.from_row(row) if row is not None else None

    def list_alert_channels(self, *, enabled_only: bool = False) -> list[AlertChannel]:
        query = "SELECT * FROM alert_channels"
        if enabled_only:
            query += " WHERE is_enabled = 1"
        query += " ORDER BY id"
        with self.database.connection() as connection:
            rows = connection.execute(query).fetchall()
        return [AlertChannel.from_row(row) for row in rows]

    def list_check_logs(self, monitor_id: int, *, limit: int = 100) -> list[CheckLog]:
        with self.database.connection() as connection:
            rows = connection.execute(
                """SELECT * FROM check_logs WHERE monitor_id = ?
                   ORDER BY checked_at DESC, id DESC LIMIT ?""",
                (monitor_id, limit),
            ).fetchall()
        return [CheckLog.from_row(row) for row in rows]

    def record_heartbeat_ping(
        self, slug: str, *, received_at: datetime | None = None
    ) -> tuple[Monitor | None, MonitorStatus | None, MonitorStatus | None]:
        received = _timestamp(received_at or utc_now())
        with self.database.connection(write=True) as connection:
            row = connection.execute(
                "SELECT * FROM monitors WHERE target = ? AND monitor_type = 'heartbeat'",
                (slug,),
            ).fetchone()
            if row is None:
                return None, None, None
            previous = MonitorStatus(row["status"])
            if previous == MonitorStatus.PAUSED:
                return Monitor.from_row(row), previous, previous
            connection.execute(
                """UPDATE monitors SET status = 'UP', last_ping_at = ?, last_checked_at = ?,
                   latency_ms = NULL, consecutive_failures = 0 WHERE id = ?""",
                (received, received, row["id"]),
            )
            connection.execute(
                """INSERT INTO check_logs (monitor_id, status, latency_ms, message, checked_at)
                   VALUES (?, 'UP', NULL, 'Heartbeat received', ?)""",
                (row["id"], received),
            )
            updated = connection.execute(
                "SELECT * FROM monitors WHERE id = ?", (row["id"],)
            ).fetchone()
            self._cleanup_logs(connection, utc_now())
        return Monitor.from_row(updated), previous, MonitorStatus.UP

    def evaluate_heartbeats(
        self, *, evaluated_at: datetime | None = None
    ) -> list[tuple[Monitor, MonitorStatus, MonitorStatus]]:
        evaluated = evaluated_at or utc_now()
        if evaluated.tzinfo is None:
            evaluated = evaluated.replace(tzinfo=timezone.utc)
        evaluated_text = _timestamp(evaluated)
        transitions: list[tuple[Monitor, MonitorStatus, MonitorStatus]] = []
        with self.database.connection(write=True) as connection:
            rows = connection.execute(
                "SELECT * FROM monitors WHERE monitor_type = 'heartbeat' AND status != 'PAUSED'"
            ).fetchall()
            for row in rows:
                reference = row["last_ping_at"] or row["created_at"]
                reference_at = datetime.fromisoformat(reference)
                elapsed = (evaluated - reference_at).total_seconds()
                monitor = Monitor.from_row(row)
                if elapsed >= monitor.interval_sec + monitor.grace_sec:
                    desired = MonitorStatus.DOWN
                elif elapsed >= monitor.interval_sec:
                    desired = MonitorStatus.LATE
                else:
                    continue
                previous = MonitorStatus(row["status"])
                if previous == desired or previous == MonitorStatus.DOWN:
                    continue
                failures = int(row["consecutive_failures"]) + 1
                connection.execute(
                    """UPDATE monitors SET status = ?, last_checked_at = ?,
                       consecutive_failures = ? WHERE id = ? AND status != 'PAUSED'""",
                    (desired.value, evaluated_text, failures, monitor.id),
                )
                connection.execute(
                    """INSERT INTO check_logs (monitor_id, status, latency_ms, message, checked_at)
                       VALUES (?, ?, NULL, ?, ?)""",
                    (
                        monitor.id,
                        desired.value,
                        "Heartbeat overdue" if desired == MonitorStatus.DOWN else "Heartbeat late",
                        evaluated_text,
                    ),
                )
                updated_row = connection.execute(
                    "SELECT * FROM monitors WHERE id = ?", (monitor.id,)
                ).fetchone()
                if updated_row is not None:
                    transitions.append(
                        (Monitor.from_row(updated_row), previous, desired)
                    )
            self._cleanup_logs(connection, utc_now())
        return transitions

    def cleanup_old_logs(self, *, now: datetime | None = None) -> int:
        cutoff = _timestamp((now or utc_now()) - timedelta(days=7))
        with self.database.connection() as connection:
            cursor = connection.execute(
                "DELETE FROM check_logs WHERE checked_at < ?", (cutoff,)
            )
            return cursor.rowcount

    @staticmethod
    def _cleanup_logs(
        connection: sqlite3.Connection, reference: str | datetime
    ) -> None:
        timestamp = (
            reference if isinstance(reference, str) else _timestamp(reference)
        )
        cutoff = _timestamp(datetime.fromisoformat(timestamp) - timedelta(days=7))
        connection.execute("DELETE FROM check_logs WHERE checked_at < ?", (cutoff,))