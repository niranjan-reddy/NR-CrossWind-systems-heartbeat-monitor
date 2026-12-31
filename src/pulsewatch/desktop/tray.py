<<<<<<< HEAD
"""Qt system tray launcher for the dashboard and monitoring service."""

from __future__ import annotations

import ipaddress
import threading
from collections.abc import Sequence

import uvicorn
from PySide6.QtCore import QObject, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from pulsewatch.config import Settings
from pulsewatch.db.database import Database
from pulsewatch.db.models import Monitor, MonitorStatus
from pulsewatch.db.repository import Repository
from pulsewatch.desktop.status_window import StatusWindow
from pulsewatch.desktop.tasks import run_background
from pulsewatch.engine.alerter import Alerter
from pulsewatch.engine.scheduler import Scheduler
from pulsewatch.web.server import create_app


class _TransitionSignals(QObject):
    changed = Signal(object, object, object)


class PulseWatchTray(QSystemTrayIcon):
    """Status-colored tray icon, menu actions, and native transition alerts."""

    def __init__(
        self,
        application: QApplication,
        window: StatusWindow,
        repository: Repository,
        scheduler: Scheduler,
        base_url: str,
        *,
        transition_signals: _TransitionSignals,
    ) -> None:
        super().__init__(application)
        self.window = window
        self.repository = repository
        self.scheduler = scheduler
        self.base_url = base_url
        self._bulk_paused_statuses: dict[int, MonitorStatus] = {}
        self.setToolTip("PulseWatch is starting")
        self.setIcon(self._status_icon(QColor("#d9a441")))

        self.menu = QMenu()
        dashboard_action = QAction("Open Web Dashboard (Browser)", self.menu)
        dashboard_action.triggered.connect(self._open_dashboard)
        status_action = QAction("Quick Status Window", self.menu)
        status_action.triggered.connect(self._show_window)
        self.pause_action = QAction("Pause All Checks", self.menu)
        self.pause_action.setCheckable(True)
        self.pause_action.toggled.connect(self._toggle_pause_all)
        quit_action = QAction("Quit", self.menu)
        quit_action.triggered.connect(application.quit)
        self.menu.addAction(dashboard_action)
        self.menu.addAction(status_action)
        self.menu.addAction(self.pause_action)
        self.menu.addSeparator()
        self.menu.addAction(quit_action)
        self.setContextMenu(self.menu)
        self.activated.connect(self._on_activated)
        self.window.monitors_updated.connect(self.update_status)
        transition_signals.changed.connect(self._show_transition)

    @Slot(object)
    def update_status(self, value: object) -> None:
        monitors: Sequence[Monitor] = list(value)
        down = sum(monitor.status in {MonitorStatus.DOWN, MonitorStatus.LATE} for monitor in monitors)
        paused = sum(monitor.status == MonitorStatus.PAUSED for monitor in monitors)
        if down:
            color = QColor("#e05260")
            state = f"{down} down or late"
        elif paused or not monitors:
            color = QColor("#d9a441")
            state = f"{paused} paused" if paused else "no monitors configured"
        else:
            color = QColor("#48b879")
            state = "all monitors operational"
        self.setIcon(self._status_icon(color))
        self.setToolTip(f"PulseWatch — {state}")

    @Slot(object, object, object)
    def _show_transition(self, monitor: Monitor, previous: MonitorStatus, current: MonitorStatus) -> None:
        if current == MonitorStatus.DOWN:
            title = f"{monitor.name} is DOWN"
            body = f"{monitor.target} changed from {previous.value} to DOWN."
            icon = QSystemTrayIcon.MessageIcon.Critical
        else:
            title = f"{monitor.name} recovered"
            body = f"{monitor.target} is back UP."
            icon = QSystemTrayIcon.MessageIcon.Information
        self.showMessage(title, body, icon, 6000)

    def _toggle_pause_all(self, paused: bool) -> None:
        self.pause_action.setEnabled(False)
        if paused:
            operation = self.repository.pause_active_monitors
        else:
            statuses = dict(self._bulk_paused_statuses)
            operation = lambda: self.repository.restore_monitor_statuses(statuses)

        def completed(result: object) -> None:
            if paused:
                self._bulk_paused_statuses = dict(result)
            else:
                self._bulk_paused_statuses.clear()
                self.scheduler.request_check_all()
            self.pause_action.setText("Resume All Checks" if paused else "Pause All Checks")
            self.pause_action.setEnabled(True)
            self.window.refresh_monitors()

        def failed(message: str) -> None:
            self.pause_action.blockSignals(True)
            self.pause_action.setChecked(not paused)
            self.pause_action.blockSignals(False)
            self.pause_action.setText("Resume All Checks" if not paused else "Pause All Checks")
            self.pause_action.setEnabled(True)
            self.showMessage("PulseWatch", f"Could not update checks: {message}")

        run_background(operation, completed, failed)

    def _open_dashboard(self) -> None:
        QDesktopServices.openUrl(QUrl(self.base_url))

    def _show_window(self) -> None:
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    @Slot(QSystemTrayIcon.ActivationReason)
    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in {
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        }:
            self._show_window()

    @staticmethod
    def _status_icon(color: QColor) -> QIcon:
        pixmap = QPixmap(32, 32)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(3, 3, 26, 26)
        painter.setBrush(color)
        painter.drawEllipse(6, 6, 20, 20)
        painter.setPen(QColor("#ffffff"))
        painter.drawLine(11, 16, 14, 19)
        painter.drawLine(14, 19, 21, 12)
        painter.end()
        return QIcon(pixmap)


def _dashboard_url(host: str, port: int) -> str:
    normalized_host = host.strip("[]")
    try:
        address = ipaddress.ip_address(normalized_host)
    except ValueError:
        address = None
    if normalized_host in {"", "*", "0.0.0.0", "::"} or (
        address is not None and address.is_unspecified
    ):
        normalized_host = "127.0.0.1"
    elif address is not None and address.version == 6:
        normalized_host = f"[{normalized_host}]"
    return f"http://{normalized_host}:{port}"


def run_desktop(settings: Settings, *, minimized: bool = False) -> int:
    """Launch the Qt tray UI while serving the monitor engine in a thread."""
    application = QApplication.instance() or QApplication([])
    application.setApplicationName("PulseWatch")
    tray_available = QSystemTrayIcon.isSystemTrayAvailable()
    application.setQuitOnLastWindowClosed(not tray_available)

    repository = Repository(Database(settings.database_path))
    transition_signals = _TransitionSignals()
    alerter = Alerter(repository, on_transition=transition_signals.changed.emit)
    app = create_app(settings, repository=repository, alerter=alerter)
    scheduler: Scheduler = app.state.scheduler
    server = uvicorn.Server(
        uvicorn.Config(
            app,
=======
"""Qt system tray launcher for the web dashboard and monitoring service."""

from __future__ import annotations

import threading

import uvicorn
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from pulsewatch.config import Settings
from pulsewatch.desktop.status_window import StatusWindow
from pulsewatch.web.server import create_app


def run_desktop(settings: Settings) -> int:
    """Launch the Qt tray UI while serving the monitor engine in a thread."""
    application = QApplication([])
    application.setApplicationName("PulseWatch")

    server = uvicorn.Server(
        uvicorn.Config(
            create_app(settings),
>>>>>>> origin/main
            host=settings.host,
            port=settings.port,
            log_level="warning",
        )
    )
    server_thread = threading.Thread(target=server.run, name="pulsewatch-web", daemon=True)
    server_thread.start()

<<<<<<< HEAD
    base_url = _dashboard_url(settings.host, settings.port)
    window = StatusWindow(
        base_url,
        repository,
        scheduler,
        hide_on_close=tray_available,
    )
    tray = PulseWatchTray(
        application,
        window,
        repository,
        scheduler,
        base_url,
        transition_signals=transition_signals,
    )
    if tray_available:
        tray.show()
    if not minimized or not tray_available:
        window.show()
=======
    base_url = f"http://{settings.host}:{settings.port}"
    window = StatusWindow(base_url)
    tray = QSystemTrayIcon(application)
    tray.setToolTip("PulseWatch monitoring active")
    menu = QMenu()
    show_action = QAction("Open status", menu)
    show_action.triggered.connect(window.show)
    quit_action = QAction("Quit", menu)
    quit_action.triggered.connect(application.quit)
    menu.addAction(show_action)
    menu.addSeparator()
    menu.addAction(quit_action)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda _: window.show())
    tray.show()
    window.show()
>>>>>>> origin/main

    try:
        return application.exec()
    finally:
<<<<<<< HEAD
        tray.hide()
=======
>>>>>>> origin/main
        server.should_exit = True
        server_thread.join(timeout=5)