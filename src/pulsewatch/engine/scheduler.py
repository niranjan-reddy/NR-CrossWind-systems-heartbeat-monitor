"""Concurrent interval scheduling and heartbeat dead-man's-switch evaluation."""

from __future__ import annotations

import asyncio
import logging

<<<<<<< HEAD
from pulsewatch.db.models import Monitor, MonitorStatus, MonitorType
=======
from pulsewatch.db.models import MonitorStatus, MonitorType
>>>>>>> origin/main
from pulsewatch.db.repository import Repository
from pulsewatch.engine.alerter import Alerter
from pulsewatch.engine.checker import Checker

logger = logging.getLogger(__name__)


class Scheduler:
    """Run each configured active check concurrently and evaluate heartbeats."""

    def __init__(
        self,
        repository: Repository,
        checker: Checker | None = None,
        alerter: Alerter | None = None,
        *,
        refresh_interval_sec: float = 1.0,
    ) -> None:
        self.repository = repository
        self.checker = checker or Checker()
        self.alerter = alerter or Alerter(repository)
        self.refresh_interval_sec = refresh_interval_sec
        self._stop_event = asyncio.Event()
        self._workers: dict[int, asyncio.Task[None]] = {}
<<<<<<< HEAD
        self._worker_configs: dict[int, tuple[object, ...]] = {}
        self._wake_events: dict[int, asyncio.Event] = {}
        self._refresh_task: asyncio.Task[None] | None = None
        self._heartbeat_task: asyncio.Task[None] | None = None
        self._heartbeat_wake = asyncio.Event()
        self._loop: asyncio.AbstractEventLoop | None = None
=======
        self._refresh_task: asyncio.Task[None] | None = None
        self._heartbeat_task: asyncio.Task[None] | None = None
>>>>>>> origin/main

    async def start(self) -> None:
        if self._refresh_task is not None:
            return
<<<<<<< HEAD
        self._loop = asyncio.get_running_loop()
=======
>>>>>>> origin/main
        self._stop_event.clear()
        await self._refresh_workers()
        self._refresh_task = asyncio.create_task(self._refresh_loop())
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())

    async def stop(self) -> None:
        self._stop_event.set()
        tasks = [
            task
            for task in [*self._workers.values(), self._refresh_task, self._heartbeat_task]
            if task is not None
        ]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._workers.clear()
<<<<<<< HEAD
        self._worker_configs.clear()
        self._wake_events.clear()
        self._refresh_task = None
        self._heartbeat_task = None
        self._loop = None

    def request_check_all(self) -> None:
        """Wake active monitor checks and heartbeat evaluation from any thread."""
        loop = self._loop
        if loop is not None and loop.is_running():
            loop.call_soon_threadsafe(self._wake_all)

    def _wake_all(self) -> None:
        for event in self._wake_events.values():
            event.set()
        self._heartbeat_wake.set()
=======
        self._refresh_task = None
        self._heartbeat_task = None
>>>>>>> origin/main

    async def _refresh_loop(self) -> None:
        while not self._stop_event.is_set():
            await self._refresh_workers()
            await self._sleep(self.refresh_interval_sec)

    async def _refresh_workers(self) -> None:
        monitors = await asyncio.to_thread(self.repository.list_monitors)
<<<<<<< HEAD
        active_monitors = {
            monitor.id: monitor
            for monitor in monitors
            if monitor.monitor_type != MonitorType.HEARTBEAT
        }
        for monitor_id, monitor in active_monitors.items():
            config = self._config_signature(monitor)
            task = self._workers.get(monitor_id)
            if task is not None and not task.done() and self._worker_configs.get(monitor_id) != config:
                task.cancel()
                task = None
            if task is None or task.done():
                wake_event = self._wake_events.setdefault(monitor_id, asyncio.Event())
                self._workers[monitor_id] = asyncio.create_task(
                    self._monitor_loop(monitor_id, wake_event),
                    name=f"pulsewatch-monitor-{monitor_id}",
                )
                self._worker_configs[monitor_id] = config
        for monitor_id in set(self._workers) - set(active_monitors):
            task = self._workers.pop(monitor_id)
            self._worker_configs.pop(monitor_id, None)
            self._wake_events.pop(monitor_id, None)
            task.cancel()

    @staticmethod
    def _config_signature(monitor: Monitor) -> tuple[object, ...]:
        return (
            monitor.monitor_type,
            monitor.target,
            monitor.interval_sec,
            monitor.grace_sec,
            monitor.expected_status,
            monitor.expected_keyword,
            monitor.http_method,
        )

    async def _monitor_loop(self, monitor_id: int, wake_event: asyncio.Event) -> None:
=======
        active_ids = {
            monitor.id
            for monitor in monitors
            if monitor.monitor_type != MonitorType.HEARTBEAT
        }
        for monitor_id in active_ids:
            task = self._workers.get(monitor_id)
            if task is None or task.done():
                self._workers[monitor_id] = asyncio.create_task(
                    self._monitor_loop(monitor_id), name=f"pulsewatch-monitor-{monitor_id}"
                )
        for monitor_id in set(self._workers) - active_ids:
            task = self._workers.pop(monitor_id)
            task.cancel()

    async def _monitor_loop(self, monitor_id: int) -> None:
>>>>>>> origin/main
        while not self._stop_event.is_set():
            monitor = await asyncio.to_thread(self.repository.get_monitor, monitor_id)
            if monitor is None:
                return
            if monitor.status == MonitorStatus.PAUSED:
<<<<<<< HEAD
                await self._wait_for_wake(wake_event, self.refresh_interval_sec)
=======
                await self._sleep(self.refresh_interval_sec)
>>>>>>> origin/main
                continue
            result = await self.checker.check(monitor)
            updated, previous, current = await asyncio.to_thread(
                self.repository.record_check,
                monitor_id,
                result.status,
                result.latency_ms,
                result.message,
<<<<<<< HEAD
                expected_monitor=monitor,
=======
>>>>>>> origin/main
            )
            if (
                updated is not None
                and previous is not None
                and current is not None
                and previous != current
            ):
                await self.alerter.alert_transition(updated, previous, current)
<<<<<<< HEAD
            await self._wait_for_wake(wake_event, monitor.interval_sec)
=======
            await self._sleep(monitor.interval_sec)
>>>>>>> origin/main

    async def _heartbeat_loop(self) -> None:
        while not self._stop_event.is_set():
            transitions = await asyncio.to_thread(self.repository.evaluate_heartbeats)
            for monitor, previous, current in transitions:
                if previous != current:
                    await self.alerter.alert_transition(monitor, previous, current)
<<<<<<< HEAD
            await self._wait_for_wake(
                self._heartbeat_wake, min(1.0, self.refresh_interval_sec)
            )

    @staticmethod
    async def _wait_for_wake(event: asyncio.Event, seconds: float) -> None:
        try:
            await asyncio.wait_for(event.wait(), timeout=max(0.01, seconds))
            event.clear()
        except asyncio.TimeoutError:
            pass
=======
            await self._sleep(min(1.0, self.refresh_interval_sec))
>>>>>>> origin/main

    async def _sleep(self, seconds: float) -> None:
        try:
            await asyncio.wait_for(self._stop_event.wait(), timeout=max(0.01, seconds))
        except asyncio.TimeoutError:
            pass