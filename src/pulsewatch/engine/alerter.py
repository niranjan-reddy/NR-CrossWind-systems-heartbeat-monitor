"""Transition-based outbound alert delivery."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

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
    ) -> None:
        self.repository = repository
        self.timeout_sec = timeout_sec
        self.client = client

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
    ) -> None:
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
        kwargs: dict[str, object]
        if channel.channel_type == ChannelType.DISCORD:
            kwargs = {"json": {"content": text}}
        elif channel.channel_type == ChannelType.SLACK:
            kwargs = {"json": {"text": text}}
        elif channel.channel_type == ChannelType.NTFY:
            kwargs = {
                "content": text.encode(),
                "headers": {"Title": f"PulseWatch: {monitor.name} is {current.value}"},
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
        except (httpx.HTTPError, ValueError) as error:
            logger.warning("Failed to send alert to channel %s: %s", channel.name, error)

    @staticmethod
    def _message(
        monitor: Monitor, previous: MonitorStatus, current: MonitorStatus
    ) -> str:
        if current == MonitorStatus.DOWN:
            return f"🔴 {monitor.name} is DOWN (was {previous.value}). Target: {monitor.target}"
        return f"🟢 {monitor.name} recovered and is UP (was {previous.value}). Target: {monitor.target}"