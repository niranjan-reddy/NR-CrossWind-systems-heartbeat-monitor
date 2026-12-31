"""Small Qt status window for desktop mode."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QMainWindow


class StatusWindow(QMainWindow):
    """Display PulseWatch's local service and heartbeat endpoint."""

    def __init__(self, base_url: str) -> None:
        super().__init__()
        self.setWindowTitle("PulseWatch")
        self.setMinimumSize(420, 160)
        self.setCentralWidget(
            QLabel(
                f"PulseWatch is running.\n\nDashboard: {base_url}\n"
                f"Heartbeat URL: {base_url}/ping/{{slug}}"
            )
        )