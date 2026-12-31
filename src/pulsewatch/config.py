"""Application settings and cross-platform data directory defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from platformdirs import user_data_dir


@dataclass(frozen=True, slots=True)
class Settings:
    host: str = "127.0.0.1"
<<<<<<< HEAD
    port: int = 8767
=======
    port: int = 8765
>>>>>>> origin/main
    database_path: Path = Path(user_data_dir("PulseWatch")) / "pulsewatch.sqlite3"

    @classmethod
    def from_environment(cls) -> Settings:
        default_path = Path(user_data_dir("PulseWatch")) / "pulsewatch.sqlite3"
        return cls(
            host=os.environ.get("PULSEWATCH_HOST", "127.0.0.1"),
<<<<<<< HEAD
            port=int(os.environ.get("PULSEWATCH_PORT", "8767")),
=======
            port=int(os.environ.get("PULSEWATCH_PORT", "8765")),
>>>>>>> origin/main
            database_path=Path(os.environ.get("PULSEWATCH_DATABASE", str(default_path))),
        )