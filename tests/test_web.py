from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from html import unescape

import httpx
import pytest

from pulsewatch.config import Settings
from pulsewatch.db.database import Database
from pulsewatch.db.models import MonitorStatus
from pulsewatch.db.repository import Repository
from pulsewatch.engine.alerter import Alerter
from pulsewatch.engine.checker import CheckResult
from pulsewatch.engine.scheduler import Scheduler
from pulsewatch.web.server import create_app


def make_repository(tmp_path, name="web.sqlite3") -> Repository:
    return Repository(Database(tmp_path / name))


@pytest.mark.asyncio
async def test_dashboard_and_htmx_partial_show_summary_history_and_heartbeat_curl(tmp_path):
    repository = make_repository(tmp_path)
    http_monitor = repository.create_monitor("API", "http", "https://example.test")
    repository.record_check(http_monitor.id, MonitorStatus.UP, 20.0, "available")
    repository.record_check(http_monitor.id, MonitorStatus.DOWN, 40.0, "unavailable")
    repository.create_monitor("Nightly", "heartbeat", "nightly-job")
    app = create_app(Settings(database_path=tmp_path / "web.sqlite3"), repository=repository)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        page = await client.get("/")
        partial = await client.get("/partials/monitors")

    assert page.status_code == 200
    assert "htmx.org" in page.text
    assert partial.status_code == 200
    partial_html = unescape(partial.text)
    assert "Total Monitors" in partial_html
    assert "Down / Late" in partial_html
    assert "50.0%" in partial_html
    assert "curl -fsS http://test/ping/nightly-job" in partial_html
    assert "20.0 ms" in partial_html


@pytest.mark.asyncio
async def test_monitor_crud_validation_and_pause_resume_uses_heartbeat_age(tmp_path):
    repository = make_repository(tmp_path)
    app = create_app(Settings(database_path=tmp_path / "web.sqlite3"), repository=repository)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        created = await client.post(
            "/api/monitors",
            json={
                "name": "Nightly backup",
                "monitor_type": "heartbeat",
                "target": "nightly-backup",
                "interval_sec": 30,
                "grace_sec": 10,
            },
        )
        monitor = created.json()
        updated = await client.put(
            f"/api/monitors/{monitor['id']}",
            json={"name": "Nightly DB backup", "interval_sec": 60},
        )
        duplicate = await client.post(
            "/api/monitors",
            json={"name": "Duplicate", "monitor_type": "tcp", "target": "nightly-backup"},
        )
        invalid_null = await client.put(
            f"/api/monitors/{monitor['id']}", json={"interval_sec": None}
        )
        paused = await client.post(f"/api/monitors/{monitor['id']}/pause")
        resumed = await client.post(f"/api/monitors/{monitor['id']}/pause")
        invalid = await client.post(
            "/api/monitors", json={"name": "Bad", "monitor_type": "tcp", "interval_sec": 0}
        )
        deleted = await client.delete(f"/api/monitors/{monitor['id']}")
        missing = await client.put(f"/api/monitors/{monitor['id']}", json={"name": "gone"})

    assert created.status_code == 201
    assert updated.status_code == 200
    assert updated.json()["name"] == "Nightly DB backup"
    assert updated.json()["interval_sec"] == 60
    assert duplicate.status_code == 409
    assert invalid_null.status_code == 422
    assert paused.status_code == 200 and paused.json()["paused"] is True
    assert resumed.status_code == 200 and resumed.json()["paused"] is False
    assert resumed.json()["monitor"]["status"] == "UP"
    assert invalid.status_code == 422
    assert deleted.status_code == 204
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_resuming_overdue_heartbeat_does_not_mark_it_healthy(tmp_path):
    repository = make_repository(tmp_path)
    monitor = repository.create_monitor(
        "Old heartbeat",
        "heartbeat",
        "old-heartbeat",
        interval_sec=10,
        grace_sec=5,
        created_at=datetime.now(timezone.utc) - timedelta(seconds=20),
    )
    app = create_app(Settings(database_path=tmp_path / "web.sqlite3"), repository=repository)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        await client.post(f"/api/monitors/{monitor.id}/pause")
        resumed = await client.post(f"/api/monitors/{monitor.id}/pause")

    assert resumed.status_code == 200
    assert resumed.json()["monitor"]["status"] == "DOWN"


@pytest.mark.asyncio
async def test_heartbeat_ping_accepts_status_query_and_request_body(tmp_path):
    repository = make_repository(tmp_path)
    monitor = repository.create_monitor("Backup", "heartbeat", "backup-job")
    repository.set_monitor_status(monitor.id, MonitorStatus.DOWN)
    app = create_app(Settings(database_path=tmp_path / "web.sqlite3"), repository=repository)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/ping/backup-job?status=fail", json={"detail": "backup failed"}
        )

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert repository.get_monitor(monitor.id).status == MonitorStatus.UP
    assert repository.get_monitor(monitor.id).last_ping_at is not None


@pytest.mark.asyncio
async def test_alert_api_reports_live_test_success_and_failure(tmp_path):
    repository = make_repository(tmp_path)

    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503 if request.url.path.endswith("/fail") else 204)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as outbound:
        alerter = Alerter(repository, client=outbound)
        app = create_app(
            Settings(database_path=tmp_path / "web.sqlite3"),
            repository=repository,
            alerter=alerter,
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            good = await client.post(
                "/api/alerts",
                json={
                    "name": "Good",
                    "channel_type": "webhook",
                    "endpoint_url": "https://alerts.test/good",
                },
            )
            bad = await client.post(
                "/api/alerts",
                json={
                    "name": "Broken",
                    "channel_type": "webhook",
                    "endpoint_url": "https://alerts.test/fail",
                },
            )
            good_test = await client.post(f"/api/alerts/{good.json()['id']}/test")
            bad_test = await client.post(f"/api/alerts/{bad.json()['id']}/test")
            missing = await client.post("/api/alerts/999/test")

    assert good.status_code == 201
    assert bad.status_code == 201
    assert good_test.status_code == 200
    assert good_test.json()["success"] is True
    assert bad_test.status_code == 502
    assert bad_test.json()["success"] is False
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_scheduler_restarts_monitor_worker_after_target_edit(tmp_path):
    repository = make_repository(tmp_path)
    monitor = repository.create_monitor("Editable", "http", "https://old.example.test")
    seen_targets: list[str] = []
    target_changed = asyncio.Event()

    class WaitingChecker:
        async def check(self, current_monitor):
            seen_targets.append(current_monitor.target)
            if current_monitor.target == "https://new.example.test":
                target_changed.set()
            await asyncio.Event().wait()
            return CheckResult(MonitorStatus.UP, 1.0, "done")

    scheduler = Scheduler(
        repository,
        checker=WaitingChecker(),
        refresh_interval_sec=0.01,
    )
    await scheduler.start()
    try:
        for _ in range(100):
            if seen_targets:
                break
            await asyncio.sleep(0.01)
        repository.update_monitor(monitor.id, {"target": "https://new.example.test"})
        await asyncio.wait_for(target_changed.wait(), timeout=1)
    finally:
        await scheduler.stop()

    assert seen_targets[0] == "https://old.example.test"
    assert "https://new.example.test" in seen_targets


def test_stale_monitor_check_cannot_overwrite_edited_configuration(tmp_path):
    repository = make_repository(tmp_path)
    monitor = repository.create_monitor("Editable", "http", "https://old.example.test")
    repository.update_monitor(monitor.id, {"target": "https://new.example.test"})

    updated, previous, current = repository.record_check(
        monitor.id,
        MonitorStatus.DOWN,
        1.0,
        "stale result",
        expected_monitor=monitor,
    )

    assert updated.target == "https://new.example.test"
    assert (previous, current) == (MonitorStatus.UP, MonitorStatus.UP)
    assert repository.list_check_logs(monitor.id) == []