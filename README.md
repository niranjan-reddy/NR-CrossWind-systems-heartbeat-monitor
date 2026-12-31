<<<<<<< HEAD
# PulseWatch

PulseWatch is a local-first uptime, TCP port, local process/Docker, and cron heartbeat monitor for Windows and Linux. It includes a FastAPI/HTMX dashboard, a Qt system tray application, SQLite persistence, and optional outbound alerts.

## Requirements and source installation

Use Python 3.12 or newer. Install from a checkout with:
=======
# NR-CrossWind-systems-heartbeat-monitor

PulseWatch is a local-first uptime, TCP port, process, Docker, and cron heartbeat monitor for Windows and Linux.

## Install and run

Use Python 3.12 or newer:
>>>>>>> origin/main

```bash
python -m pip install -r requirements.txt
python -m pip install -e .
```

<<<<<<< HEAD
Run the desktop tray application in a graphical session:

```bash
pulsewatch
pulsewatch --minimized
```

Run the web dashboard and monitoring daemon without initializing Qt (for servers, containers, and machines without a display):
=======
Run the local web dashboard and monitoring daemon without a display:
>>>>>>> origin/main

```bash
pulsewatch --headless
```

<<<<<<< HEAD
The dashboard defaults to `http://127.0.0.1:8767`. Set `PULSEWATCH_HOST`, `PULSEWATCH_PORT`, or `PULSEWATCH_DATABASE`, or use `--host`, `--port`, and `--database`. The default SQLite database is stored in the platform-specific PulseWatch user-data directory (typically `%LOCALAPPDATA%\PulseWatch` on Windows and `~/.local/share/PulseWatch` on Linux).

## Dashboard and monitors

Open `http://127.0.0.1:8767` to view the dashboard. It refreshes monitor cards every five seconds and shows summary state, retained-check uptime, latency history, and copyable heartbeat commands. Use the dashboard forms to add or edit HTTP, TCP, process, Docker, heartbeat, and alert-channel entries; monitor cards include pause/resume and delete controls.

HTTP monitors make asynchronous GET or HEAD requests and can check the expected status and an optional response keyword. TCP monitors connect to a `host:port`; process monitors look for a local process, and Docker monitors use the local Docker CLI when available. Create a heartbeat monitor in the dashboard and copy its generated slug. A missed interval changes it to `LATE`; missing its grace period changes it to `DOWN`.

The API also exposes monitor creation/update/deletion and pause controls at `/api/monitors`, and alert-channel creation/testing at `/api/alerts`. Heartbeat requests accept `GET` and `POST` at `/ping/<slug>`. An optional `status` query parameter and request body are accepted as caller metadata; receiving a ping always records the time and confirms the heartbeat as `UP` (it does not report a failed job as `DOWN`).

## Windows desktop installation

For end users, run the generated `PulseWatch-Setup-v1.0.0.exe` and follow the installer. It installs a per-user desktop application with Start Menu shortcuts. The optional **Start PulseWatch minimized when I sign in** task adds a per-user Windows login entry; unchecking it leaves auto-start disabled. The database is stored in the current user's PulseWatch data directory.

To build the Windows installer on Windows 10/11, install Python 3.12 or newer and Inno Setup 6, then run PowerShell from the project checkout:

```powershell
powershell -ExecutionPolicy Bypass -File .\build\windows\build_windows.ps1
```

The script creates the icon, builds a native Windows `onedir` bundle, and invokes Inno Setup. The installer is written to `dist\PulseWatch-Setup-v1.0.0.exe`. Build on the Windows architecture you intend to distribute; PyInstaller does not cross-compile Windows binaries from Linux.

## Linux desktop and headless server

For a source installation, `python3 -m pip install -e .` installs the `pulsewatch` command. Run `pulsewatch` from a graphical desktop to use the tray app, or `pulsewatch --headless` on a server. The headless flag does not import or initialize Qt.

To create native Linux packages, use a supported Debian/Ubuntu build host with Python 3.12+, `python3-venv`, and `dpkg-deb` available:

```bash
./build/linux/build_linux.sh
```

The script builds for the host architecture (`x86_64` → `amd64`, or `arm64` → `arm64`) and writes `pulsewatch_1.0.0_<arch>.deb` and `PulseWatch-linux-1.0.0-<arch>.tar.gz` under `dist/`. Build separately on each target architecture. The Debian package installs the app, `pulsewatch` command, desktop launcher, icon, and systemd unit. Install it with:

```bash
sudo apt install ./dist/pulsewatch_1.0.0_amd64.deb
pulsewatch
```

Use the matching package filename for ARM64. The portable archive can be extracted and run without installation:

```bash
tar -xzf PulseWatch-linux-1.0.0-amd64.tar.gz
cd PulseWatch-linux-1.0.0-amd64
./pulsewatch
```

Run `./pulsewatch --headless` instead to start only its web/monitoring service.

The Debian package declares its Qt XCB runtime dependency; on Debian-based systems using the portable archive, install `libxcb-cursor0` for desktop mode (headless mode does not initialize Qt). Other Linux distributions may require their equivalent XCB runtime package.

## Install as a Linux systemd service

After installing the `.deb`, run the helper from the project checkout as root; it installs/enables the packaged unit and starts PulseWatch:

```bash
sudo ./build/linux/install_service.sh
systemctl status pulsewatch
journalctl -u pulsewatch -f
```

For a portable release archive, extract it, change into its release directory, and run `sudo ./install_service.sh`. The helper copies the bundled executable to `/opt/pulsewatch/PulseWatch`, installs the unit, and enables it. The service runs with a systemd-managed dynamic user and stores its database at `/var/lib/pulsewatch/pulsewatch.sqlite3`. Manage it with `sudo systemctl stop pulsewatch` and `sudo systemctl disable pulsewatch`.

The supplied service binds to `0.0.0.0:8767` so remote heartbeat clients can reach it. Restrict access with a host/network firewall to trusted clients; there is no built-in authentication or TLS, and the dashboard/API and heartbeat endpoints must not be exposed directly to the public internet. For remote access, use a trusted VPN or a TLS reverse proxy with authentication and appropriate access controls.

## Cron and script heartbeats

Create a heartbeat monitor, copy its slug from the dashboard, and make the job request the ping endpoint when the work completes. For a job scheduled every five minutes, a crontab entry can be:

```cron
*/5 * * * * curl -fsS --max-time 10 "http://127.0.0.1:8767/ping/REPLACE_WITH_SLUG" >/dev/null
```

Use the server's reachable address instead of `127.0.0.1` when the job runs on another machine. Set the heartbeat interval and grace period to allow for the job schedule and expected runtime. `curl` exits unsuccessfully on connection/HTTP errors, so cron can log a failed ping; the optional `?status=fail` value is currently accepted as caller metadata only and still confirms a received ping as `UP`.

## ntfy.sh mobile push alerts

Install the ntfy mobile app on Android or iOS, choose a unique topic, and subscribe to that topic in the app. In the PulseWatch dashboard, add an alert channel with type **ntfy** and an endpoint such as `https://ntfy.sh/your-unique-topic`; enable it and use the channel's test action. PulseWatch posts the alert text and monitor title to that URL on state transitions.

Public `ntfy.sh` topics do not provide confidentiality, and PulseWatch currently does not configure ntfy authorization headers. Do not include secrets or sensitive monitor details in notifications; use an appropriately secured self-hosted notification setup when access control is required.

## Development and verification

Run the test suite from the repository root:

```bash
python -m pytest -q
```
=======
The dashboard defaults to `http://127.0.0.1:8765`. Set `PULSEWATCH_HOST`, `PULSEWATCH_PORT`, and `PULSEWATCH_DATABASE` to customize the bind address or SQLite file. The default database is stored under the platform-specific `PulseWatch` user data directory.

Create monitors and alert channels through `pulsewatch.db.Repository`. Heartbeat monitor slugs are generated when no target is supplied; configure the job to request `GET` or `POST http://<host>:8765/ping/<slug>` on its schedule. A missed interval changes the heartbeat to `LATE`, and missing the configured grace period changes it to `DOWN`.

For desktop mode, run `pulsewatch` (without `--headless`) on a system with Qt6 and a graphical session. The tray app serves the same dashboard and monitor engine.
>>>>>>> origin/main
