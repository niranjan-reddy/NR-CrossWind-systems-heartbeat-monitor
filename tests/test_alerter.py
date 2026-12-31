from __future__ import annotations

import httpx
import pytest

from pulsewatch.db.database import Database
from pulsewatch.db.models import MonitorStatus
from pulsewatch.db.repository import Repository
from pulsewatch.engine.alerter import Alerter


@pytest.mark.asyncio
async def test_alerts_use_channel_specific_payloads_and_skip_disabled(tmp_path):
    repository = Repository(Database(tmp_path / "alerts.sqlite3"))
    monitor = repository.create_monitor("API", "http", "https://example.invalid")
    for channel_type in ("webhook", "ntfy", "discord", "slack"):
        repository.add_alert_channel(channel_type, channel_type, f"https://example.invalid/{channel_type}")
    repository.add_alert_channel(
        "disabled", "webhook", "https://example.invalid/disabled", is_enabled=False
    )
    captured: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        alerter = Alerter(repository, client=client)
        await alerter.alert_transition(monitor, MonitorStatus.UP, MonitorStatus.DOWN)
        await alerter.alert_transition(monitor, MonitorStatus.DOWN, MonitorStatus.LATE)
        await alerter.alert_transition(monitor, MonitorStatus.LATE, MonitorStatus.DOWN)

    assert len(captured) == 8
    requests = {request.url.path.rsplit("/", 1)[-1]: request for request in captured}
    assert requests["webhook"].headers["content-type"] == "application/json"
    assert b"monitor_status_changed" in requests["webhook"].content
    assert requests["ntfy"].headers["title"].startswith("PulseWatch: API is DOWN")
    assert b"API is DOWN" in requests["ntfy"].content
    assert b"content" in requests["discord"].content
    assert b"text" in requests["slack"].content


@pytest.mark.asyncio
async def test_channel_http_failure_does_not_escape_dispatch(tmp_path):
    repository = Repository(Database(tmp_path / "alert-error.sqlite3"))
    monitor = repository.create_monitor("API", "http", "https://example.invalid")
    repository.add_alert_channel("broken", "webhook", "https://example.invalid/broken")

    def fail(_: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    async with httpx.AsyncClient(transport=httpx.MockTransport(fail)) as client:
        await Alerter(repository, client=client).alert_transition(
            monitor, MonitorStatus.UP, MonitorStatus.DOWN
        )


@pytest.mark.asyncio
async def test_recovery_transition_sends_webhook(tmp_path):
    repository = Repository(Database(tmp_path / "recovery-alert.sqlite3"))
    monitor = repository.create_monitor("API", "http", "https://example.invalid")
    repository.add_alert_channel("recovery", "webhook", "https://example.invalid/recovery")
    captured: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        await Alerter(repository, client=client).alert_transition(
            monitor, MonitorStatus.DOWN, MonitorStatus.UP
        )

    assert len(captured) == 1
    assert captured[0].content
    assert b'"previous_status":"DOWN"' in captured[0].content
    assert b'"status":"UP"' in captured[0].content