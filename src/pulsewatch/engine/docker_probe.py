"""Compatibility wrapper for an asynchronous Docker availability probe."""

from __future__ import annotations

from pulsewatch.engine.checker import CheckResult, Checker


async def inspect_container(container_name: str, *, timeout_sec: float = 10.0) -> CheckResult:
    """Return the running state of a local Docker container."""
    return await Checker(timeout_sec=timeout_sec)._check_docker(container_name)