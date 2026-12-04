"""Захват монитора или окна Windows: dxcam с фолбэком на mss."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Slot

from core.workers import CaptureWorker
from sources.base import BaseSource

_ORPHAN_WORKERS: list[CaptureWorker] = []


def _forget_orphan_worker(worker: CaptureWorker) -> None:
    try:
        _ORPHAN_WORKERS.remove(worker)
    except ValueError:
        pass


class ScreenSource(BaseSource):
    kind = "screen"

    def __init__(
        self,
        name: str,
        monitor_index: int = 0,
        hwnd: Optional[int] = None,
        fps: int = 30,
        parent=None,
    ) -> None:
        super().__init__(name, None, parent)
        self.monitor_index = monitor_index
        self.hwnd = hwnd
        self.fps = fps
        self.backend_name = "запуск…"

        self._worker = CaptureWorker(
            monitor_index=monitor_index,
            hwnd=hwnd,
            fps=fps,
        )
        self._worker.frame_ready.connect(self._publish)
        self._worker.backend_changed.connect(self._on_backend_changed)
        self._worker.capture_error.connect(self._on_error)

    # ------------------------------------------------------------------
    def start(self) -> None:
        super().start()
        if not self._worker.isRunning():
            self._worker.start()

    def stop(self) -> None:
        super().stop()
        if not self._worker.isRunning():
            return
        self._worker.request_stop()
        if not self._worker.wait(1500):
            for signal, slot in (
                (self._worker.frame_ready, self._publish),
                (self._worker.backend_changed, self._on_backend_changed),
                (self._worker.capture_error, self._on_error),
            ):
                try:
                    signal.disconnect(slot)
                except (RuntimeError, TypeError):
                    pass
            worker = self._worker
            _ORPHAN_WORKERS.append(worker)
            worker.finished.connect(
                lambda _=None, w=worker: _forget_orphan_worker(w)
            )

    def info(self) -> str:
        target = "окно" if self.hwnd is not None else f"экран {self.monitor_index + 1}"
        return f"{self.name} · {target} · {self.backend_name}"

    @Slot(str)
    def _on_backend_changed(self, backend: str) -> None:
        self.backend_name = backend
        self.changed.emit()
