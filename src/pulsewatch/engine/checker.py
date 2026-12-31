"""Asynchronous implementations of PulseWatch's supported monitor checks."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx
import psutil

from pulsewatch.db.models import Monitor, MonitorStatus, MonitorType


@dataclass(frozen=True, slots=True)
class CheckResult:
    status: MonitorStatus
    latency_ms: float | None
    message: str


class Checker:
    """Run monitor checks without blocking the asyncio event loop."""

    def __init__(
        self,
        *,
        timeout_sec: float = 10.0,
        process_lookup: Callable[[str], bool] | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.timeout_sec = timeout_sec
        self.process_lookup = process_lookup or self._process_exists
        self.http_client = http_client

    async def check(self, monitor: Monitor) -> CheckResult:
        if monitor.monitor_type == MonitorType.HTTP:
            return await self._check_http(monitor)
        if monitor.monitor_type == MonitorType.TCP:
            return await self._check_tcp(monitor.target)
        if monitor.monitor_type == MonitorType.PROCESS:
            return await self._check_process(monitor.target)
        if monitor.monitor_type == MonitorType.DOCKER:
            return await self._check_docker(monitor.target)
        return CheckResult(
            MonitorStatus.DOWN, None, "Heartbeat monitors are evaluated separately"
        )

    async def _check_http(self, monitor: Monitor) -> CheckResult:
        started = time.perf_counter()
        try:
            if self.http_client is not None:
                response = await self.http_client.request(
                    monitor.http_method, monitor.target
                )
            else:
                async with httpx.AsyncClient(
                    timeout=self.timeout_sec, follow_redirects=True
                ) as client:
                    response = await client.request(monitor.http_method, monitor.target)
            latency = (time.perf_counter() - started) * 1000
            valid_status = (
                response.status_code == monitor.expected_status
                if monitor.expected_status is not None
                else 200 <= response.status_code < 400
            )
            valid_keyword = (
                monitor.expected_keyword is None
                or monitor.expected_keyword in response.text
            )
            if not valid_status:
                return CheckResult(
                    MonitorStatus.DOWN,
                    latency,
                    f"Unexpected HTTP status {response.status_code}",
                )
            if not valid_keyword:
                return CheckResult(
                    MonitorStatus.DOWN, latency, "Expected response keyword was not found"
                )
            return CheckResult(
                MonitorStatus.UP, latency, f"HTTP {response.status_code}"
            )
        except (httpx.HTTPError, TimeoutError, ValueError) as error:
            latency = (time.perf_counter() - started) * 1000
            return CheckResult(MonitorStatus.DOWN, latency, f"HTTP check failed: {error}")

    async def _check_tcp(self, target: str) -> CheckResult:
        started = time.perf_counter()
        try:
            host, port = self._split_host_port(target)
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port), timeout=self.timeout_sec
            )
            del reader
            writer.close()
            try:
                await writer.wait_closed()
            except (ConnectionError, OSError):
                pass
            latency = (time.perf_counter() - started) * 1000
            return CheckResult(MonitorStatus.UP, latency, f"TCP connection to {target} succeeded")
        except (OSError, ValueError, TimeoutError, asyncio.TimeoutError) as error:
            latency = (time.perf_counter() - started) * 1000
            return CheckResult(MonitorStatus.DOWN, latency, f"TCP check failed: {error}")

    async def _check_process(self, process_name: str) -> CheckResult:
        started = time.perf_counter()
        try:
            running = await asyncio.to_thread(self.process_lookup, process_name)
        except (OSError, psutil.Error) as error:
            latency = (time.perf_counter() - started) * 1000
            return CheckResult(MonitorStatus.DOWN, latency, f"Process check failed: {error}")
        latency = (time.perf_counter() - started) * 1000
        if running:
            return CheckResult(MonitorStatus.UP, latency, f"Process {process_name} is running")
        return CheckResult(MonitorStatus.DOWN, latency, f"Process {process_name} is not running")

    async def _check_docker(self, container_name: str) -> CheckResult:
        started = time.perf_counter()
        try:
            process = await asyncio.create_subprocess_exec(
                "docker",
                "inspect",
                "--format={{.State.Running}}",
                container_name,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(), timeout=self.timeout_sec
                )
            except asyncio.TimeoutError:
                process.kill()
                await process.communicate()
                raise
            latency = (time.perf_counter() - started) * 1000
            if process.returncode == 0 and stdout.decode(errors="replace").strip().lower() == "true":
                return CheckResult(MonitorStatus.UP, latency, f"Docker container {container_name} is running")
            detail = stderr.decode(errors="replace").strip()
            message = detail or f"Docker container {container_name} is not running"
            return CheckResult(MonitorStatus.DOWN, latency, message)
        except (OSError, asyncio.TimeoutError, TimeoutError) as error:
            latency = (time.perf_counter() - started) * 1000
            return CheckResult(
                MonitorStatus.DOWN, latency, f"Docker check unavailable or failed: {error}"
            )

    @staticmethod
    def _split_host_port(target: str) -> tuple[str, int]:
        if target.startswith("["):
            host, separator, port_text = target[1:].partition("]:")
            if not separator:
                raise ValueError("IPv6 TCP targets must use [host]:port format")
        else:
            host, separator, port_text = target.rpartition(":")
            if not separator:
                raise ValueError("TCP target must be in host:port format")
        port = int(port_text)
        if not host or not 1 <= port <= 65535:
            raise ValueError("TCP host or port is invalid")
        return host, port

    @staticmethod
    def _process_exists(process_name: str) -> bool:
        normalized = process_name.casefold()
        for process in psutil.process_iter(attrs=["name"]):
            try:
                name = process.info.get("name")
                if name and name.casefold() == normalized:
                    return True
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return False