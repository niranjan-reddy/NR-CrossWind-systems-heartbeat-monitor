from __future__ import annotations

import subprocess
import sys
import textwrap


def test_headless_entrypoint_uses_default_port_without_importing_qt():
    script = textwrap.dedent(
        """
        import sys
        import uvicorn
        from pulsewatch.web import server

        calls = {}
        uvicorn.run = lambda app, **kwargs: calls.update(kwargs)
        server.create_app = lambda settings: object()
        sys.argv = ["pulsewatch", "--headless"]

        from pulsewatch.main import main
        main()

        assert calls == {"host": "127.0.0.1", "port": 8767}
        assert "PySide6" not in sys.modules
        assert "pulsewatch.desktop.tray" not in sys.modules
        """
    )
    completed = subprocess.run(
        [sys.executable, "-c", script],
        check=False,
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 0, completed.stderr