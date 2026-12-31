"""Transition-based outbound alert delivery."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
<<<<<<< HEAD
from typing import Callable
=======
>>>>>>> origin/main

import httpx

from pulsewatch.db.models import AlertChannel, ChannelType, Monitor, MonitorStatus
from pulsewatch.db.repository import Repository

logger = logging.getLogger(__name__)


class Alerter:
    """Send monitor state changes to enabled webhook and push channels."""

    def __init__(
        self,
        repository: Repository,
        *,
        timeout_sec: float = 10.0,
        client: httpx.AsyncClient | None = None,
<<<<<<< HEAD
        on_transition: Callable[[Monitor, MonitorStatus, MonitorStatus], None] | None = None,
=======
>>>>>>> origin/main
    ) -> None:
        self.repository = repository
        self.timeout_sec = timeout_sec
        self.client = client
<<<<<<< HEAD
        self.on_transition = on_transition
=======
>>>>>>> origin/main

    async def alert_transition(
        self,
        monitor: Monitor,
        previous: MonitorStatus,
        current: MonitorStatus,
    ) -> None:
        if not (
            (
                current == MonitorStatus.DOWN
                and previous not in {MonitorStatus.DOWN, MonitorStatus.PAUSED}
            )
            or (previous == MonitorStatus.DOWN and current == MonitorStatus.UP)
        ):
            return
<<<<<<< HEAD
        if self.on_transition is not None:
            try:
                self.on_transition(monitor, previous, current)
            except Exception:
                logger.exception("Desktop transition notification failed")
=======
>>>>>>> origin/main
        channels = await asyncio.to_thread(
            self.repository.list_alert_channels, enabled_only=True
        )
        await asyncio.gather(
            *(self.send(channel, monitor, previous, current) for channel in channels),
            return_exceptions=True,
        )

    async def send(
        self,
        channel: AlertChannel,
        monitor: Monitor,
        previous: MonitorStatus,
        current: MonitorStatus,
<<<<<<< HEAD
    ) -> bool:
=======
    ) -> None:
>>>>>>> origin/main
        text = self._message(monitor, previous, current)
        payload = {
            "event": "monitor_status_changed",
            "monitor": {
                "id": monitor.id,
                "name": monitor.name,
                "type": monitor.monitor_type.value,
                "target": monitor.target,
            },
            "previous_status": previous.value,
            "status": current.value,
            "message": text,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
<<<<<<< HEAD
        return await self._post(
            channel, text, payload, f"PulseWatch: {monitor.name} is {current.value}"
        )

    async def test_channel(self, channel: AlertChannel) -> bool:
        """Send a one-off notification and return whether the endpoint accepted it."""
        text = f"PulseWatch test notification for alert channel {channel.name}."
        payload = {
            "event": "alert_channel_test",
            "channel": channel.name,
            "message": text,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        return await self._post(channel, text, payload, f"PulseWatch test: {channel.name}")

    async def _post(
        self,
        channel: AlertChannel,
        text: str,
        payload: dict[str, object],
        title: str,
    ) -> bool:
=======
>>>>>>> origin/main
        kwargs: dict[str, object]
        if channel.channel_type == ChannelType.DISCORD:
            kwargs = {"json": {"content": text}}
        elif channel.channel_type == ChannelType.SLACK:
            kwargs = {"json": {"text": text}}
        elif channel.channel_type == ChannelType.NTFY:
            kwargs = {
                "content": text.encode(),
<<<<<<< HEAD
                "headers": {"Title": title},
=======
                "headers": {"Title": f"PulseWatch: {monitor.name} is {current.value}"},
>>>>>>> origin/main
            }
        else:
            kwargs = {"json": payload}

        try:
            if self.client is not None:
                response = await self.client.post(channel.endpoint_url, **kwargs)
                response.raise_for_status()
            else:
                async with httpx.AsyncClient(timeout=self.timeout_sec) as client:
                    response = await client.post(channel.endpoint_url, **kwargs)
                    response.raise_for_status()
<<<<<<< HEAD
            return True
        except (httpx.HTTPError, ValueError) as error:
            logger.warning("Failed to send alert to channel %s: %s", channel.name, error)
            return False
=======
        except (httpx.HTTPError, ValueError) as error:
            logger.warning("Failed to send alert to channel %s: %s", channel.name, error)
>>>>>>> origin/main

    @staticmethod
    def _message(
        monitor: Monitor, previous: MonitorStatus, current: MonitorStatus
    ) -> str:
        if current == MonitorStatus.DOWN:
            return f"🔴 {monitor.name} is DOWN (was {previous.value}). Target: {monitor.target}"
        return f"🟢 {monitor.name} recovered and is UP (was {previous.value}). Target: {monitor.target}"