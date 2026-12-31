"""Small helpers for keeping blocking work off the Qt GUI thread."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot


class _TaskSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str)


class _TaskCallbacks(QObject):
    def __init__(
        self,
        succeeded: Callable[[Any], None],
        failed: Callable[[str], None] | None,
    ) -> None:
        super().__init__()
        self._success_callback = succeeded
        self._failure_callback = failed

    @Slot(object)
    def on_succeeded(self, result: Any) -> None:
        self._success_callback(result)

    @Slot(str)
    def on_failed(self, message: str) -> None:
        if self._failure_callback is not None:
            self._failure_callback(message)


class _BackgroundTask(QRunnable):
    def __init__(self, function: Callable[[], Any]) -> None:
        super().__init__()
        self.function = function
        self.signals = _TaskSignals()
        self.callbacks: _TaskCallbacks | None = None

    def run(self) -> None:
        try:
            result = self.function()
        except Exception as error:
            self.signals.failed.emit(str(error))
        else:
            self.signals.succeeded.emit(result)


def run_background(
    function: Callable[[], Any],
    succeeded: Callable[[Any], None],
    failed: Callable[[str], None] | None = None,
) -> None:
    task = _BackgroundTask(function)
    task.callbacks = _TaskCallbacks(succeeded, failed)
    task.signals.succeeded.connect(task.callbacks.on_succeeded)
    task.signals.failed.connect(task.callbacks.on_failed)
    QThreadPool.globalInstance().start(task)