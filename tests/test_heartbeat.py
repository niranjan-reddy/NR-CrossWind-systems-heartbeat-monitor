from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from pulsewatch.config import Settings
from pulsewatch.db.database import Database
from pulsewatch.db.models import MonitorStatus
from pulsewatch.db.repository import Repository
from pulsewatch.engine.checker import CheckResult
from pulsewatch.engine.scheduler import Scheduler
from pulsewatch.web.server import create_app


@pytest.fixture
def repository(tmp_path):
    return Repository(Database(tmp_path / "heartbeat.sqlite3"))


def test_heartbeat_late_down_and_ping_recovery(repository):
    created = datetime(2026, 12, 31, 10, tzinfo=timezone.utc)
    monitor = repository.create_monitor(
        "Nightly job",
        "heartbeat",
        "nightly-job",
        interval_sec=60,
        grace_sec=30,
        created_at=created,
    )

    assert repository.evaluate_heartbeats(
        evaluated_at=created + timedelta(seconds=59)
    ) == []
    late = repository.evaluate_heartbeats(
        evaluated_at=created + timedelta(seconds=60)
    )
    assert [(old, new) for _, old, new in late] == [
        (MonitorStatus.UP, MonitorStatus.LATE)
    ]
    assert repository.get_monitor(monitor.id).status == MonitorStatus.LATE

    down = repository.evaluate_heartbeats(
        evaluated_at=created + timedelta(seconds=90)
    )
    assert [(old, new) for _, old, new in down] == [
        (MonitorStatus.LATE, MonitorStatus.DOWN)
    ]
    assert repository.evaluate_heartbeats(
        evaluated_at=created + timedelta(seconds=120)
    ) == []

    recovered, previous, current = repository.record_heartbeat_ping(
        "nightly-job", received_at=created + timedelta(seconds=95)
    )
    assert recovered.status == MonitorStatus.UP
    assert (previous, current) == (MonitorStatus.DOWN, MonitorStatus.UP)
    assert recovered.last_ping_at == created + timedelta(seconds=95)


def test_heartbeat_slug_is_generated_and_paused_monitor_is_not_changed(repository):
    monitor = repository.create_monitor("Generated", "heartbeat", interval_sec=5)
    assert monitor.target
    assert "/" not in monitor.target
    repository.set_monitor_status(monitor.id, MonitorStatus.PAUSED)

    unchanged, previous, current = repository.record_heartbeat_ping(monitor.target)

    assert unchanged.status == MonitorStatus.PAUSED
    assert (previous, current) == (MonitorStatus.PAUSED, MonitorStatus.PAUSED)
    assert repository.evaluate_heartbeats(
        evaluated_at=monitor.created_at + timedelta(days=1)
    ) == []


def test_database_uses_wal_and_removes_logs_older_than_seven_days(repository):
    monitor = repository.create_monitor("retention", "tcp", "127.0.0.1:1234")
    now = datetime.now(timezone.utc)
    repository.record_check(
        monitor.id,
        MonitorStatus.UP,
        1.0,
        "old check",
        checked_at=now - timedelta(days=8),
    )
    repository.record_check(monitor.id, MonitorStatus.UP, 1.0, "fresh check")

    with repository.database.connection() as connection:
        journal_mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
    logs = repository.list_check_logs(monitor.id)

    assert journal_mode.lower() == "wal"
    assert [log.message for log in logs] == ["fresh check"]


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["get", "post"])
async def test_heartbeat_route_accepts_get_and_post(tmp_path, method):
    repository = Repository(Database(tmp_path / f"{method}.sqlite3"))
    monitor = repository.create_monitor(
        "Route job", "heartbeat", "route-job", interval_sec=60
    )
    app = create_app(
        Settings(database_path=tmp_path / f"{method}.sqlite3"), repository=repository
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await getattr(client, method)(f"/ping/{monitor.target}")
        missing = await client.get("/ping/not-a-slug")

    assert response.status_code == 200
    assert response.json()["monitor_id"] == monitor.id
    assert missing.status_code == 404
    assert repository.get_monitor(monitor.id).last_ping_at is not None


@pytest.mark.asyncio
async def test_scheduler_runs_non_heartbeat_checks(repository):
    monitor = repository.create_monitor("scheduled", "tcp", "127.0.0.1:1")

    class DownChecker:
        async def check(self, _monitor) -> CheckResult:
            return CheckResult(MonitorStatus.DOWN, 1.0, "test failure")

    scheduler = Scheduler(repository, checker=DownChecker(), refresh_interval_sec=0.02)
    await scheduler.start()
    try:
        for _ in range(20):
            current = repository.get_monitor(monitor.id)
            if current.status == MonitorStatus.DOWN:
                break
            await asyncio.sleep(0.01)
    finally:
        await scheduler.stop()

    assert repository.get_monitor(monitor.id).status == MonitorStatus.DOWN