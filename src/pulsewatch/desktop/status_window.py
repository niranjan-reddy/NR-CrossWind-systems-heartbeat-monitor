<<<<<<< HEAD
"""Compact Qt window showing live monitor status."""

from __future__ import annotations

from html import escape
from pathlib import Path

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QHeaderView,
    QLabel,
    QMainWindow,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pulsewatch.db.models import Monitor
from pulsewatch.db.repository import Repository
from pulsewatch.desktop.tasks import run_background
from pulsewatch.engine.scheduler import Scheduler


class StatusWindow(QMainWindow):
    """Display monitor state and let users request immediate checks."""

    monitors_updated = Signal(object)

    def __init__(
        self,
        base_url: str,
        repository: Repository,
        scheduler: Scheduler,
        *,
        hide_on_close: bool = True,
    ) -> None:
        super().__init__()
        self.repository = repository
        self.scheduler = scheduler
        self.hide_on_close = hide_on_close
        self._fetching = False
        self.setWindowTitle("PulseWatch — Quick Status")
        self.setMinimumSize(720, 420)
        self.resize(860, 500)

        title = QLabel("PulseWatch")
        title.setObjectName("windowTitle")
        safe_url = escape(base_url, quote=True)
        dashboard = QLabel(f"Dashboard:  <a href=\"{safe_url}\">{safe_url}</a>")
        dashboard.setOpenExternalLinks(True)
        dashboard.setTextFormat(Qt.TextFormat.RichText)
        heartbeat = QLabel(f"Heartbeat endpoint: {base_url}/ping/{{slug}}")
        self.refresh_button = QPushButton("Test All Now")
        self.refresh_button.setObjectName("primaryButton")
        self.refresh_button.clicked.connect(self._test_all_now)

        header = QWidget()
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 8)
        header_layout.addWidget(title)
        header_layout.addWidget(dashboard)
        header_layout.addWidget(heartbeat)
        header_layout.addWidget(self.refresh_button, alignment=Qt.AlignmentFlag.AlignLeft)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Monitor", "Type", "Target", "Status", "Latency"])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header_view.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)

        self.footer = QLabel("Loading monitor status…")
        layout = QVBoxLayout()
        layout.addWidget(header)
        layout.addWidget(self.table, stretch=1)
        layout.addWidget(self.footer)
        content = QWidget()
        content.setLayout(layout)
        self.setCentralWidget(content)
        self.setStyleSheet(Path(__file__).with_name("styles.qss").read_text(encoding="utf-8"))

        self.monitors_updated.connect(self._render_monitors)
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setInterval(2500)
        self._refresh_timer.timeout.connect(self.refresh_monitors)
        self._refresh_timer.start()
        QTimer.singleShot(0, self.refresh_monitors)

    def refresh_monitors(self) -> None:
        """Fetch monitor records away from the GUI thread."""
        if self._fetching:
            return
        self._fetching = True

        def loaded(monitors: object) -> None:
            self._fetching = False
            self.monitors_updated.emit(monitors)

        def failed(message: str) -> None:
            self._fetching = False
            self.footer.setText(f"Unable to refresh monitor status: {message}")

        run_background(self.repository.list_monitors, loaded, failed)

    def _render_monitors(self, value: object) -> None:
        monitors = list(value)
        self.table.setRowCount(len(monitors))
        for row, monitor in enumerate(monitors):
            assert isinstance(monitor, Monitor)
            self.table.setItem(row, 0, QTableWidgetItem(monitor.name))
            self.table.setItem(row, 1, QTableWidgetItem(monitor.monitor_type.value.upper()))
            self.table.setItem(row, 2, QTableWidgetItem(monitor.target))
            status = QLabel(monitor.status.value)
            status.setObjectName("statusPill")
            status.setProperty("status", monitor.status.value.lower())
            status.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setCellWidget(row, 3, status)
            latency = f"{monitor.latency_ms:.1f} ms" if monitor.latency_ms is not None else "—"
            self.table.setItem(row, 4, QTableWidgetItem(latency))
        self.footer.setText(
            f"{len(monitors)} monitor(s) · refreshed just now"
            if monitors
            else "No monitors configured yet. Add one from the web dashboard."
        )

    def _test_all_now(self) -> None:
        self.scheduler.request_check_all()
        self.footer.setText("Immediate checks requested…")
        self.refresh_monitors()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.hide_on_close:
            self.hide()
            event.accept()
        else:
            super().closeEvent(event)
=======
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
>>>>>>> origin/main
