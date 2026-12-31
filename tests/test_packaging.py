from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_icon_generator_writes_256_pixel_png_and_ico(tmp_path):
    subprocess.run(
        [
            sys.executable,
            str(PROJECT_ROOT / "build" / "make_icon.py"),
            "--output-root",
            str(tmp_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    png_path = tmp_path / "linux" / "pulsewatch.png"
    ico_path = tmp_path / "windows" / "pulsewatch.ico"
    with Image.open(png_path) as png:
        assert png.format == "PNG"
        assert png.size == (256, 256)
    with Image.open(ico_path) as ico:
        assert ico.format == "ICO"
        assert (256, 256) in ico.ico.sizes()


def test_pyinstaller_specs_include_runtime_assets_and_uvicorn_imports():
    windows_spec = (PROJECT_ROOT / "build" / "windows" / "PulseWatch.spec").read_text()
    linux_spec = (PROJECT_ROOT / "build" / "linux" / "PulseWatch-linux.spec").read_text()

    for spec in (windows_spec, linux_spec):
        assert "styles.qss" in spec
        assert "pulsewatch/web/templates" in spec
        assert 'collect_submodules("uvicorn")' in spec
        assert 'name="PulseWatch"' in spec
    assert "console=False" in windows_spec
    assert "console=True" in linux_spec
    assert "pulsewatch.ico" in windows_spec


def test_windows_installer_has_optional_minimized_login_startup():
    installer = (PROJECT_ROOT / "build" / "windows" / "installer.iss").read_text()
    build_script = (PROJECT_ROOT / "build" / "windows" / "build_windows.ps1").read_text()

    assert "PulseWatch-Setup-v{#AppVersion}" in installer
    assert 'Name: "startup"' in installer
    assert "--minimized" in installer
    assert "uninsdeletevalue" in installer
    assert "PyInstaller" in build_script
    assert "ISCC" in build_script


def test_linux_release_script_packages_deb_and_tar_for_supported_architectures():
    script = (PROJECT_ROOT / "build" / "linux" / "build_linux.sh").read_text()

    assert "dpkg-deb --build --root-owner-group" in script
    assert "libxcb-cursor0" in script
    assert 'tar -czf "$TAR_PATH"' in script
    assert "x86_64)" in script and "DEB_ARCH=amd64" in script
    assert "aarch64|arm64)" in script and "DEB_ARCH=arm64" in script
    assert '"$PROJECT_ROOT/dist"' in script


def test_linux_service_uses_persistent_state_and_headless_all_interface_bind():
    service = (PROJECT_ROOT / "build" / "linux" / "pulsewatch.service").read_text()
    helper = (PROJECT_ROOT / "build" / "linux" / "install_service.sh").read_text()

    assert "DynamicUser=yes" in service
    assert "StateDirectory=pulsewatch" in service
    assert "PULSEWATCH_DATABASE=/var/lib/pulsewatch/pulsewatch.sqlite3" in service
    assert "--headless --host 0.0.0.0" in service
    assert "systemctl enable --now pulsewatch.service" in helper


def test_linux_shell_scripts_pass_bash_syntax_check():
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("bash is not installed")

    for script in (
        PROJECT_ROOT / "build" / "linux" / "build_linux.sh",
        PROJECT_ROOT / "build" / "linux" / "install_service.sh",
        PROJECT_ROOT / "build" / "linux" / "pulsewatch",
    ):
        subprocess.run([bash, "-n", str(script)], check=True)