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
            host=settings.host,
            port=settings.port,
            log_level="warning",
        )
    )
    server_thread = threading.Thread(target=server.run, name="pulsewatch-web", daemon=True)
    server_thread.start()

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

    try:
        return application.exec()
    finally:
        server.should_exit = True
        server_thread.join(timeout=5)