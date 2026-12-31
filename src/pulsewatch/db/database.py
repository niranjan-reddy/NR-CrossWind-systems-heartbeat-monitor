"""SQLite database initialization and connection management."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from platformdirs import user_data_dir


class Database:
    """Provide short-lived SQLite connections with WAL enabled."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else Path(user_data_dir("PulseWatch")) / "pulsewatch.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connection(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        if write:
            connection.execute("BEGIN IMMEDIATE")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS monitors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    monitor_type TEXT NOT NULL CHECK (
                        monitor_type IN ('http', 'tcp', 'process', 'docker', 'heartbeat')
                    ),
                    target TEXT NOT NULL UNIQUE,
                    interval_sec INTEGER NOT NULL CHECK (interval_sec > 0),
                    grace_sec INTEGER NOT NULL DEFAULT 0 CHECK (grace_sec >= 0),
                    expected_status INTEGER,
                    status TEXT NOT NULL DEFAULT 'UP' CHECK (
                        status IN ('UP', 'DOWN', 'LATE', 'PAUSED')
                    ),
                    last_checked_at TEXT,
                    last_ping_at TEXT,
                    latency_ms REAL,
                    consecutive_failures INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    expected_keyword TEXT,
                    http_method TEXT NOT NULL DEFAULT 'GET' CHECK (http_method IN ('GET', 'HEAD'))
                );

                CREATE TABLE IF NOT EXISTS check_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    monitor_id INTEGER NOT NULL REFERENCES monitors(id) ON DELETE CASCADE,
                    status TEXT NOT NULL CHECK (status IN ('UP', 'DOWN', 'LATE', 'PAUSED')),
                    latency_ms REAL,
                    message TEXT NOT NULL,
                    checked_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_check_logs_monitor_checked
                    ON check_logs (monitor_id, checked_at DESC);

                CREATE TABLE IF NOT EXISTS alert_channels (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    channel_type TEXT NOT NULL CHECK (
                        channel_type IN ('webhook', 'ntfy', 'discord', 'slack')
                    ),
                    endpoint_url TEXT NOT NULL,
                    is_enabled INTEGER NOT NULL DEFAULT 1 CHECK (is_enabled IN (0, 1))
                );
                """
            )
