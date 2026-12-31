#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
APP_BUNDLE="$SCRIPT_DIR/PulseWatch"
APP_DIR="/opt/pulsewatch/PulseWatch"
APP_BINARY="$APP_DIR/PulseWatch"

if [ "$(id -u)" -ne 0 ]; then
    printf 'Run this helper as root, for example: sudo %s\n' "$0" >&2
    exit 1
fi
if ! command -v systemctl >/dev/null 2>&1; then
    printf 'systemctl is required to install the PulseWatch service.\n' >&2
    exit 1
fi

if [ -d "$APP_BUNDLE" ]; then
    install -d -m 0755 "$APP_DIR"
    cp -a "$APP_BUNDLE/." "$APP_DIR/"
elif [ ! -x "$APP_BINARY" ]; then
    printf 'Install the Debian package or run this helper from an extracted Linux release bundle.\n' >&2
    exit 1
fi

if [ -f "$SCRIPT_DIR/pulsewatch.service" ]; then
    UNIT_SOURCE="$SCRIPT_DIR/pulsewatch.service"
elif [ -f /usr/lib/systemd/system/pulsewatch.service ]; then
    UNIT_SOURCE=/usr/lib/systemd/system/pulsewatch.service
elif [ -f /lib/systemd/system/pulsewatch.service ]; then
    UNIT_SOURCE=/lib/systemd/system/pulsewatch.service
else
    printf 'Could not locate pulsewatch.service.\n' >&2
    exit 1
fi

install -D -m 0644 "$UNIT_SOURCE" /etc/systemd/system/pulsewatch.service
systemctl daemon-reload
systemctl enable --now pulsewatch.service
printf 'PulseWatch service is enabled. Check it with: systemctl status pulsewatch\n'