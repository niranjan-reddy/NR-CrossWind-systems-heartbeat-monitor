"""Persistence operations and atomic monitor state transitions."""

from __future__ import annotations

import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
<<<<<<< HEAD
from typing import Mapping, TypedDict
=======
>>>>>>> origin/main

from pulsewatch.db.database import Database
from pulsewatch.db.models import (
    AlertChannel,
    ChannelType,
    CheckLog,
    Monitor,
    MonitorStatus,
    MonitorType,
)


<<<<<<< HEAD
class MonitorDashboardData(TypedDict):
    uptime_percent: float | None
    history: list[CheckLog]


=======
>>>>>>> origin/main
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

<<<<<<< HEAD
    def update_monitor(
        self, monitor_id: int, updates: dict[str, object]
    ) -> Monitor | None:
        allowed = {
            "name",
            "monitor_type",
            "target",
            "interval_sec",
            "grace_sec",
            "expected_status",
            "expected_keyword",
            "http_method",
        }
        if not updates:
            return self.get_monitor(monitor_id)
        if not updates.keys() <= allowed:
            raise ValueError("Unsupported monitor fields")
        values = dict(updates)
        if "monitor_type" in values:
            values["monitor_type"] = MonitorType(values["monitor_type"]).value
        if "interval_sec" in values and int(values["interval_sec"]) <= 0:
            raise ValueError("interval_sec must be greater than zero")
        if "grace_sec" in values and int(values["grace_sec"]) < 0:
            raise ValueError("grace_sec cannot be negative")
        if "http_method" in values:
            method = str(values["http_method"]).upper()
            if method not in {"GET", "HEAD"}:
                raise ValueError("http_method must be GET or HEAD")
            values["http_method"] = method
        if "target" in values and not values["target"]:
            raise ValueError("target cannot be empty")

        assignments = ", ".join(f"{field} = ?" for field in values)
        parameters = [*values.values(), monitor_id]
        with self.database.connection(write=True) as connection:
            cursor = connection.execute(
                f"UPDATE monitors SET {assignments} WHERE id = ?", parameters
            )
            if cursor.rowcount == 0:
                return None
            row = connection.execute(
                "SELECT * FROM monitors WHERE id = ?", (monitor_id,)
            ).fetchone()
        return Monitor.from_row(row) if row is not None else None

    def delete_monitor(self, monitor_id: int) -> bool:
        with self.database.connection(write=True) as connection:
            cursor = connection.execute("DELETE FROM monitors WHERE id = ?", (monitor_id,))
        return cursor.rowcount > 0

    def toggle_monitor_pause(
        self, monitor_id: int, *, resumed_at: datetime | None = None
    ) -> tuple[Monitor | None, bool, MonitorStatus | None, MonitorStatus | None]:
        now = resumed_at or utc_now()
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        now_text = _timestamp(now)
        with self.database.connection(write=True) as connection:
            row = connection.execute(
                "SELECT * FROM monitors WHERE id = ?", (monitor_id,)
            ).fetchone()
            if row is None:
                return None, False, None, None
            previous = MonitorStatus(row["status"])
            if previous != MonitorStatus.PAUSED:
                connection.execute(
                    "UPDATE monitors SET status = 'PAUSED' WHERE id = ?", (monitor_id,)
                )
                current = MonitorStatus.PAUSED
                paused = True
            else:
                if row["monitor_type"] == MonitorType.HEARTBEAT.value:
                    reference = datetime.fromisoformat(row["last_ping_at"] or row["created_at"])
                    elapsed = (now - reference).total_seconds()
                    interval_sec = int(row["interval_sec"])
                    grace_sec = int(row["grace_sec"])
                    if elapsed >= interval_sec + grace_sec:
                        current = MonitorStatus.DOWN
                    elif elapsed >= interval_sec:
                        current = MonitorStatus.LATE
                    else:
                        current = MonitorStatus.UP
                else:
                    current = MonitorStatus.UP
                connection.execute(
                    """UPDATE monitors SET status = ?, consecutive_failures = ? WHERE id = ?""",
                    (current.value, int(current != MonitorStatus.UP), monitor_id),
                )
                if current in {MonitorStatus.LATE, MonitorStatus.DOWN}:
                    connection.execute(
                        """INSERT INTO check_logs
                           (monitor_id, status, latency_ms, message, checked_at)
                           VALUES (?, ?, NULL, 'Heartbeat overdue while paused', ?)""",
                        (monitor_id, current.value, now_text),
                    )
                    self._cleanup_logs(connection, now_text)
                paused = False
            updated = connection.execute(
                "SELECT * FROM monitors WHERE id = ?", (monitor_id,)
            ).fetchone()
        return (
            Monitor.from_row(updated) if updated is not None else None,
            paused,
            previous,
            current,
        )

    def dashboard_data(
        self, *, history_limit: int = 20
    ) -> tuple[list[Monitor], dict[int, MonitorDashboardData]]:
        """Fetch monitors, seven-day uptime, and recent history in two queries."""
        cutoff = _timestamp(utc_now() - timedelta(days=7))
        with self.database.connection() as connection:
            monitor_rows = connection.execute(
                "SELECT * FROM monitors ORDER BY created_at, id"
            ).fetchall()
            monitors = [Monitor.from_row(row) for row in monitor_rows]
            if not monitors:
                return [], {}
            monitor_ids = [monitor.id for monitor in monitors]
            placeholders = ",".join("?" for _ in monitor_ids)
            aggregates = connection.execute(
                f"""SELECT monitor_id, COUNT(*) AS sample_count,
                           SUM(CASE WHEN status = 'UP' THEN 1 ELSE 0 END) AS up_count
                    FROM check_logs
                    WHERE monitor_id IN ({placeholders}) AND checked_at >= ?
                      AND status != 'PAUSED'
                    GROUP BY monitor_id""",
                (*monitor_ids, cutoff),
            ).fetchall()
            histories = connection.execute(
                f"""SELECT * FROM (
                        SELECT check_logs.*,
                               ROW_NUMBER() OVER (
                                   PARTITION BY monitor_id
                                   ORDER BY checked_at DESC, id DESC
                               ) AS history_order
                        FROM check_logs
                        WHERE monitor_id IN ({placeholders}) AND checked_at >= ?
                    ) WHERE history_order <= ?
                    ORDER BY monitor_id, checked_at, id""",
                (*monitor_ids, cutoff, history_limit),
            ).fetchall()

        stats: dict[int, MonitorDashboardData] = {
            monitor.id: {"uptime_percent": None, "history": []} for monitor in monitors
        }
        for row in aggregates:
            count = int(row["sample_count"])
            monitor_stats = stats[int(row["monitor_id"])]
            monitor_stats["uptime_percent"] = (
                100.0 * int(row["up_count"]) / count if count else None
            )
        for row in histories:
            stats[int(row["monitor_id"])]["history"].append(CheckLog.from_row(row))
        return monitors, stats

=======
>>>>>>> origin/main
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

<<<<<<< HEAD
    def pause_active_monitors(self) -> dict[int, MonitorStatus]:
        """Pause active monitors and return their previous states for restoration."""
        with self.database.connection(write=True) as connection:
            rows = connection.execute(
                "SELECT id, status FROM monitors WHERE status != 'PAUSED'"
            ).fetchall()
            previous = {
                int(row["id"]): MonitorStatus(row["status"]) for row in rows
            }
            connection.execute(
                "UPDATE monitors SET status = 'PAUSED' WHERE status != 'PAUSED'"
            )
        return previous

    def restore_monitor_statuses(
        self, statuses: Mapping[int, MonitorStatus | str]
    ) -> int:
        """Restore only monitors paused by a matching bulk-pause operation."""
        restored = 0
        with self.database.connection(write=True) as connection:
            for monitor_id, status in statuses.items():
                cursor = connection.execute(
                    "UPDATE monitors SET status = ? WHERE id = ? AND status = 'PAUSED'",
                    (MonitorStatus(status).value, monitor_id),
                )
                restored += cursor.rowcount
        return restored

=======
>>>>>>> origin/main
    def record_check(
        self,
        monitor_id: int,
        status: MonitorStatus | str,
        latency_ms: float | None,
        message: str,
        checked_at: datetime | None = None,
<<<<<<< HEAD
        expected_monitor: Monitor | None = None,
=======
>>>>>>> origin/main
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
<<<<<<< HEAD
            if expected_monitor is not None and (
                row["monitor_type"] != expected_monitor.monitor_type.value
                or row["target"] != expected_monitor.target
                or int(row["interval_sec"]) != expected_monitor.interval_sec
                or int(row["grace_sec"]) != expected_monitor.grace_sec
                or row["expected_status"] != expected_monitor.expected_status
                or row["expected_keyword"] != expected_monitor.expected_keyword
                or row["http_method"] != expected_monitor.http_method
            ):
                return Monitor.from_row(row), previous, previous
=======
>>>>>>> origin/main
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