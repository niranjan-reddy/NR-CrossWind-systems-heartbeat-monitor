from __future__ import annotations

import asyncio

import httpx
import pytest

from pulsewatch.db.database import Database
from pulsewatch.db.models import MonitorStatus
from pulsewatch.db.repository import Repository
from pulsewatch.engine.checker import Checker


@pytest.fixture
def repository(tmp_path):
    return Repository(Database(tmp_path / "checker.sqlite3"))


@pytest.mark.asyncio
async def test_http_checks_expected_status_and_keyword(repository):
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        return httpx.Response(201, text="service ready")

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        monitor = repository.create_monitor(
            "http test",
            "http",
            "https://pulsewatch.invalid/health",
            expected_status=201,
            expected_keyword="ready",
        )
        result = await Checker(http_client=client).check(monitor)

    assert result.status == MonitorStatus.UP
    assert result.latency_ms is not None
    assert "201" in result.message


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "body", "expected_status", "keyword", "message"),
    [
        (503, "ready", 200, None, "Unexpected HTTP status"),
        (200, "not available", 200, "ready", "keyword was not found"),
    ],
)
async def test_http_fails_unmatched_status_or_keyword(
    repository, status_code, body, expected_status, keyword, message
):
    def respond(_: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, text=body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        monitor = repository.create_monitor(
            f"http {status_code}",
            "http",
            f"https://pulsewatch.invalid/{status_code}",
            expected_status=expected_status,
            expected_keyword=keyword,
        )
        result = await Checker(http_client=client).check(monitor)

    assert result.status == MonitorStatus.DOWN
    assert message in result.message


@pytest.mark.asyncio
async def test_tcp_connects_to_local_port(repository):
    server = await asyncio.start_server(
        lambda _reader, writer: writer.close(), "127.0.0.1", 0
    )
    port = server.sockets[0].getsockname()[1]
    try:
        monitor = repository.create_monitor("tcp test", "tcp", f"127.0.0.1:{port}")
        result = await Checker().check(monitor)
    finally:
        server.close()
        await server.wait_closed()

    assert result.status == MonitorStatus.UP


@pytest.mark.asyncio
async def test_tcp_rejects_invalid_target(repository):
    monitor = repository.create_monitor("bad tcp", "tcp", "missing-port")

    result = await Checker().check(monitor)

    assert result.status == MonitorStatus.DOWN
    assert "host:port" in result.message


@pytest.mark.asyncio
async def test_process_check_uses_cross_platform_name_lookup(repository):
    monitor = repository.create_monitor("process", "process", "demo-service")
    checker = Checker(process_lookup=lambda name: name == "demo-service")

    result = await checker.check(monitor)

    assert result.status == MonitorStatus.UP
    assert "is running" in result.message


@pytest.mark.asyncio
async def test_missing_docker_cli_reports_down(repository, monkeypatch):
    monitor = repository.create_monitor("docker", "docker", "missing-container")

    async def missing_cli(*_args, **_kwargs):
        raise FileNotFoundError("docker executable not found")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", missing_cli)
    result = await Checker().check(monitor)

    assert result.status == MonitorStatus.DOWN
    assert "Docker check unavailable" in result.message