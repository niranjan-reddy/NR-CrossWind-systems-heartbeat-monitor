"""PulseWatch command-line entry point."""

from __future__ import annotations

import argparse
from pathlib import Path

<<<<<<< HEAD
from pulsewatch.config import Settings


def _port(value: str) -> int:
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port
=======
import uvicorn

from pulsewatch.config import Settings
from pulsewatch.web.server import create_app
>>>>>>> origin/main


def main() -> None:
    parser = argparse.ArgumentParser(description="PulseWatch uptime and heartbeat monitor")
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run only the local web dashboard and monitoring daemon",
    )
    parser.add_argument("--host", help="Bind address (defaults to PULSEWATCH_HOST or 127.0.0.1)")
<<<<<<< HEAD
    parser.add_argument("--port", type=_port, help="Listen port (defaults to PULSEWATCH_PORT or 8767)")
    parser.add_argument("--database", help="SQLite database file path")
    parser.add_argument(
        "--minimized",
        action="store_true",
        help="Start the desktop application hidden in the system tray",
    )
=======
    parser.add_argument("--port", type=int, help="Listen port (defaults to PULSEWATCH_PORT or 8765)")
    parser.add_argument("--database", help="SQLite database file path")
>>>>>>> origin/main
    arguments = parser.parse_args()
    defaults = Settings.from_environment()
    settings = Settings(
        host=arguments.host or defaults.host,
<<<<<<< HEAD
        port=arguments.port if arguments.port is not None else defaults.port,
=======
        port=arguments.port or defaults.port,
>>>>>>> origin/main
        database_path=Path(arguments.database) if arguments.database else defaults.database_path,
    )

    if arguments.headless:
<<<<<<< HEAD
        import uvicorn

        from pulsewatch.web.server import create_app

=======
>>>>>>> origin/main
        uvicorn.run(create_app(settings), host=settings.host, port=settings.port)
        return

    from pulsewatch.desktop.tray import run_desktop

<<<<<<< HEAD
    raise SystemExit(run_desktop(settings, minimized=arguments.minimized))
=======
    raise SystemExit(run_desktop(settings))
>>>>>>> origin/main


if __name__ == "__main__":
    main()