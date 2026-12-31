# NR-CrossWind-systems-heartbeat-monitor

PulseWatch is a local-first uptime, TCP port, process, Docker, and cron heartbeat monitor for Windows and Linux.

## Install and run

Use Python 3.12 or newer:

```bash
python -m pip install -r requirements.txt
python -m pip install -e .
```

Run the local web dashboard and monitoring daemon without a display:

```bash
pulsewatch --headless
```

The dashboard defaults to `http://127.0.0.1:8765`. Set `PULSEWATCH_HOST`, `PULSEWATCH_PORT`, and `PULSEWATCH_DATABASE` to customize the bind address or SQLite file. The default database is stored under the platform-specific `PulseWatch` user data directory.

Create monitors and alert channels through `pulsewatch.db.Repository`. Heartbeat monitor slugs are generated when no target is supplied; configure the job to request `GET` or `POST http://<host>:8765/ping/<slug>` on its schedule. A missed interval changes the heartbeat to `LATE`, and missing the configured grace period changes it to `DOWN`.

For desktop mode, run `pulsewatch` (without `--headless`) on a system with Qt6 and a graphical session. The tray app serves the same dashboard and monitor engine.
