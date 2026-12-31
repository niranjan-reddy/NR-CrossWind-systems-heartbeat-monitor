"""Concurrent interval scheduling and heartbeat dead-man's-switch evaluation."""

from __future__ import annotations

import asyncio
import logging

from pulsewatch.db.models import MonitorStatus, MonitorType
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
        self._refresh_task: asyncio.Task[None] | None = None
        self._heartbeat_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        if self._refresh_task is not None:
            return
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
        self._refresh_task = None
        self._heartbeat_task = None

    async def _refresh_loop(self) -> None:
        while not self._stop_event.is_set():
            await self._refresh_workers()
            await self._sleep(self.refresh_interval_sec)

    async def _refresh_workers(self) -> None:
        monitors = await asyncio.to_thread(self.repository.list_monitors)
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
        while not self._stop_event.is_set():
            monitor = await asyncio.to_thread(self.repository.get_monitor, monitor_id)
            if monitor is None:
                return
            if monitor.status == MonitorStatus.PAUSED:
                await self._sleep(self.refresh_interval_sec)
                continue
            result = await self.checker.check(monitor)
            updated, previous, current = await asyncio.to_thread(
                self.repository.record_check,
                monitor_id,
                result.status,
                result.latency_ms,
                result.message,
            )
            if (
                updated is not None
                and previous is not None
                and current is not None
                and previous != current
            ):
                await self.alerter.alert_transition(updated, previous, current)
            await self._sleep(monitor.interval_sec)

    async def _heartbeat_loop(self) -> None:
        while not self._stop_event.is_set():
            transitions = await asyncio.to_thread(self.repository.evaluate_heartbeats)
            for monitor, previous, current in transitions:
                if previous != current:
                    await self.alerter.alert_transition(monitor, previous, current)
            await self._sleep(min(1.0, self.refresh_interval_sec))

    async def _sleep(self, seconds: float) -> None:
        try:
            await asyncio.wait_for(self._stop_event.wait(), timeout=max(0.01, seconds))
        except asyncio.TimeoutError:
            pass