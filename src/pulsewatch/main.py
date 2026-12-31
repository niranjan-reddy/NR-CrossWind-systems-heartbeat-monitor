"""PulseWatch command-line entry point."""

from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from pulsewatch.config import Settings
from pulsewatch.web.server import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="PulseWatch uptime and heartbeat monitor")
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run only the local web dashboard and monitoring daemon",
    )
    parser.add_argument("--host", help="Bind address (defaults to PULSEWATCH_HOST or 127.0.0.1)")
    parser.add_argument("--port", type=int, help="Listen port (defaults to PULSEWATCH_PORT or 8765)")
    parser.add_argument("--database", help="SQLite database file path")
    arguments = parser.parse_args()
    defaults = Settings.from_environment()
    settings = Settings(
        host=arguments.host or defaults.host,
        port=arguments.port or defaults.port,
        database_path=Path(arguments.database) if arguments.database else defaults.database_path,
    )

    if arguments.headless:
        uvicorn.run(create_app(settings), host=settings.host, port=settings.port)
        return

    from pulsewatch.desktop.tray import run_desktop

    raise SystemExit(run_desktop(settings))


if __name__ == "__main__":
    main()