# Project Rules & Architecture Guidelines

## Role & Stack
You are an expert Cross-Platform Python Systems & DevOps Engineer. Build "PulseWatch", a local-first Uptime, TCP Port, Local Process/Docker & Cron Job Heartbeat Monitor for Windows, Linux, and Web.
- **Runtime:** Python 3.12+ (strictly cross-platform for Windows 10/11 and Linux Ubuntu/Debian/Fedora).
- **Monitoring & Scheduling Engine:** `asyncio` + `httpx` (async HTTP/HTTPS checks) + `psutil` (local port/process checks) + SQLite (`sqlite3` in WAL mode).
- **Web Dashboard & Webhook Receiver:** `FastAPI` + `Uvicorn` + `Jinja2` + `HTMX` + `TailwindCSS` (CDN).
- **Desktop GUI (Windows & Linux):** `PySide6` (Qt6) — cross-platform system tray icon (`QSystemTrayIcon`), native desktop notifications, and status window. Must also support `--headless` CLI flag to run purely as a background web/monitoring daemon on Linux servers without X11/Wayland.
- **Packaging:**
  - **Windows:** `PyInstaller` + `Inno Setup` (`.iss`).
  - **Linux:** `PyInstaller` + `AppImage` / `.deb` packaging script + `systemd` user/system service unit file.

## Coding Standards
- Enforce strict type hints (`typing`), PEP 8, and `pathlib.Path`.
- Use `platformdirs.user_data_dir("PulseWatch")` for cross-platform storage (`%APPDATA%/PulseWatch` on Windows, `~/.local/share/PulseWatch` on Linux).
- Never block the `asyncio` event loop or Qt GUI thread: run HTTP/TCP checks asynchronously using `asyncio` and `httpx.AsyncClient`.
- Support outbound alert webhooks (Discord, Slack, Telegram, ntfy.sh, or custom HTTP POST JSON) so users get instant push notifications on Android/iOS without needing a proprietary cloud relay.
- Write comprehensive `pytest` and `pytest-asyncio` tests for monitors, cron grace-period calculations, and alerting logic.


