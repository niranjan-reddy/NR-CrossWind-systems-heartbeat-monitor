from __future__ import annotations

import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication

from pulsewatch.config import Settings
from pulsewatch.db.database import Database
from pulsewatch.db.models import MonitorStatus
from pulsewatch.db.repository import Repository
from pulsewatch.desktop.status_window import StatusWindow
from pulsewatch.desktop.tray import PulseWatchTray, _TransitionSignals, _dashboard_url
from pulsewatch.engine.scheduler import Scheduler


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


def test_wildcard_dashboard_urls_use_a_local_browser_address():
    assert _dashboard_url("0.0.0.0", 8767) == "http://127.0.0.1:8767"
    assert _dashboard_url("::", 8767) == "http://127.0.0.1:8767"
    assert _dashboard_url("2001:db8::1", 8767) == "http://[2001:db8::1]:8767"


def test_status_window_renders_monitors_and_tray_uses_status_precedence(qt_app, tmp_path):
    repository = Repository(Database(tmp_path / "desktop.sqlite3"))
    monitor = repository.create_monitor("API", "http", "https://example.test")
    scheduler = Scheduler(repository)
    window = StatusWindow(
        "http://127.0.0.1:8767", repository, scheduler, hide_on_close=False
    )
    window._render_monitors([monitor])
    assert window.table.rowCount() == 1
    assert window.table.item(0, 0).text() == "API"

    tray = PulseWatchTray(
        qt_app,
        window,
        repository,
        scheduler,
        "http://127.0.0.1:8767",
        transition_signals=_TransitionSignals(),
    )
    tray.update_status([monitor])
    assert "all monitors operational" in tray.toolTip()

    repository.set_monitor_status(monitor.id, MonitorStatus.LATE)
    late = repository.get_monitor(monitor.id)
    repository.set_monitor_status(monitor.id, MonitorStatus.PAUSED)
    paused = repository.get_monitor(monitor.id)
    tray.update_status([late, paused])
    assert "down or late" in tray.toolTip()
    tray.update_status([paused])
    assert "paused" in tray.toolTip()
    tray.hide()
    window.close()


def test_minimized_cli_option_is_forwarded_to_desktop(monkeypatch):
    from pulsewatch import main as entrypoint
    from pulsewatch.desktop import tray

    captured: dict[str, object] = {}

    def fake_run_desktop(settings: Settings, *, minimized: bool = False) -> int:
        captured["settings"] = settings
        captured["minimized"] = minimized
        return 0

    monkeypatch.setattr(tray, "run_desktop", fake_run_desktop)
    monkeypatch.setattr(sys, "argv", ["pulsewatch", "--minimized", "--port", "8123"])
    with pytest.raises(SystemExit) as exited:
        entrypoint.main()

    assert exited.value.code == 0
    assert captured["minimized"] is True
    assert captured["settings"].port == 8123