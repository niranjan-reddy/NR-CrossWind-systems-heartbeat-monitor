#!/usr/bin/env bash
set -euo pipefail
umask 022

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PROJECT_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/../.." && pwd)"
RELEASE_VERSION="1.0.0"

command -v python3 >/dev/null 2>&1 || {
    printf 'Python 3.12 or newer is required.\n' >&2
    exit 1
}
PYTHON_VERSION="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)' || {
    printf 'Python 3.12 or newer is required; found %s.\n' "$PYTHON_VERSION" >&2
    exit 1
}
command -v dpkg-deb >/dev/null 2>&1 || {
    printf 'dpkg-deb is required to create the Debian package.\n' >&2
    exit 1
}

case "$(uname -m)" in
    x86_64)
        DEB_ARCH=amd64
        ;;
    aarch64|arm64)
        DEB_ARCH=arm64
        ;;
    *)
        printf 'Unsupported build architecture: %s (expected x86_64 or arm64).\n' "$(uname -m)" >&2
        exit 1
        ;;
esac

WORK_DIR="$(mktemp -d "$SCRIPT_DIR/.pulsewatch-build.XXXXXX")"
cleanup() {
    rm -rf -- "$WORK_DIR"
}
trap cleanup EXIT

VENV="$WORK_DIR/venv"
python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install --upgrade pip
"$VENV/bin/python" -m pip install --editable "$PROJECT_ROOT" pyinstaller

"$VENV/bin/python" "$PROJECT_ROOT/build/make_icon.py" --output-root "$PROJECT_ROOT/build"
"$VENV/bin/python" -m PyInstaller \
    --clean \
    --noconfirm \
    --distpath "$WORK_DIR/pyinstaller-dist" \
    --workpath "$WORK_DIR/pyinstaller-work" \
    "$SCRIPT_DIR/PulseWatch-linux.spec"

BUILT_APP="$WORK_DIR/pyinstaller-dist/PulseWatch"
if [ ! -x "$BUILT_APP/PulseWatch" ]; then
    printf 'PyInstaller did not produce the expected PulseWatch executable.\n' >&2
    exit 1
fi

PACKAGE_ROOT="$WORK_DIR/package-root"
install -d \
    "$PACKAGE_ROOT/DEBIAN" \
    "$PACKAGE_ROOT/opt/pulsewatch" \
    "$PACKAGE_ROOT/usr/bin" \
    "$PACKAGE_ROOT/usr/share/applications" \
    "$PACKAGE_ROOT/usr/share/doc/pulsewatch" \
    "$PACKAGE_ROOT/usr/share/icons/hicolor/256x256/apps" \
    "$PACKAGE_ROOT/lib/systemd/system"
cp -a "$BUILT_APP" "$PACKAGE_ROOT/opt/pulsewatch/PulseWatch"
ln -s /opt/pulsewatch/PulseWatch/PulseWatch "$PACKAGE_ROOT/usr/bin/pulsewatch"
install -m 0644 "$SCRIPT_DIR/pulsewatch.desktop" "$PACKAGE_ROOT/usr/share/applications/pulsewatch.desktop"
install -m 0644 "$PROJECT_ROOT/build/linux/pulsewatch.png" "$PACKAGE_ROOT/usr/share/icons/hicolor/256x256/apps/pulsewatch.png"
install -m 0644 "$SCRIPT_DIR/pulsewatch.service" "$PACKAGE_ROOT/lib/systemd/system/pulsewatch.service"
install -m 0644 "$PROJECT_ROOT/README.md" "$PACKAGE_ROOT/usr/share/doc/pulsewatch/README.md"
install -m 0644 "$PROJECT_ROOT/CHANGELOG.md" "$PACKAGE_ROOT/usr/share/doc/pulsewatch/CHANGELOG.md"
install -m 0644 "$PROJECT_ROOT/LICENSE" "$PACKAGE_ROOT/usr/share/doc/pulsewatch/copyright"

cat > "$PACKAGE_ROOT/DEBIAN/control" <<CONTROL
Package: pulsewatch
Version: $RELEASE_VERSION
Section: utils
Priority: optional
Architecture: $DEB_ARCH
Maintainer: PulseWatch contributors <pulsewatch@example.invalid>
Depends: libc6, libstdc++6, libxcb-cursor0
Suggests: systemd
Description: Local-first uptime and cron heartbeat monitor
 PulseWatch monitors HTTP, TCP, local processes, Docker containers, and cron
 heartbeats with a local dashboard and optional outbound alert channels.
CONTROL
chmod 0644 "$PACKAGE_ROOT/DEBIAN/control"

DEB_NAME="pulsewatch_${RELEASE_VERSION}_${DEB_ARCH}.deb"
DEB_PATH="$WORK_DIR/$DEB_NAME"
dpkg-deb --build --root-owner-group "$PACKAGE_ROOT" "$DEB_PATH"

BUNDLE_NAME="PulseWatch-linux-${RELEASE_VERSION}-${DEB_ARCH}"
RELEASE_ROOT="$WORK_DIR/release/$BUNDLE_NAME"
install -d "$RELEASE_ROOT"
cp -a "$BUILT_APP" "$RELEASE_ROOT/PulseWatch"
install -m 0755 "$SCRIPT_DIR/pulsewatch" "$RELEASE_ROOT/pulsewatch"
install -m 0755 "$SCRIPT_DIR/install_service.sh" "$RELEASE_ROOT/install_service.sh"
install -m 0644 "$SCRIPT_DIR/pulsewatch.service" "$RELEASE_ROOT/pulsewatch.service"
install -m 0644 "$SCRIPT_DIR/pulsewatch.desktop" "$RELEASE_ROOT/pulsewatch.desktop"
install -m 0644 "$PROJECT_ROOT/build/linux/pulsewatch.png" "$RELEASE_ROOT/pulsewatch.png"
install -m 0644 "$PROJECT_ROOT/README.md" "$RELEASE_ROOT/README.md"
install -m 0644 "$PROJECT_ROOT/CHANGELOG.md" "$RELEASE_ROOT/CHANGELOG.md"
install -m 0644 "$PROJECT_ROOT/LICENSE" "$RELEASE_ROOT/LICENSE"

TAR_NAME="PulseWatch-linux-${RELEASE_VERSION}-${DEB_ARCH}.tar.gz"
TAR_PATH="$WORK_DIR/$TAR_NAME"
tar -czf "$TAR_PATH" -C "$WORK_DIR/release" "$BUNDLE_NAME"

RELEASE_DIR="$PROJECT_ROOT/dist"
mkdir -p "$RELEASE_DIR"
mv -f "$DEB_PATH" "$RELEASE_DIR/$DEB_NAME"
mv -f "$TAR_PATH" "$RELEASE_DIR/$TAR_NAME"
printf 'Created %s and %s\n' "$RELEASE_DIR/$DEB_NAME" "$RELEASE_DIR/$TAR_NAME"