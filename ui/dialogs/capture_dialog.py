from __future__ import annotations

from typing import List, Optional, Tuple

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QPushButton, QSpinBox, QWidget


def _list_windows() -> List[Tuple[int, str]]:
    """Список видимых окон Windows для диалога захвата."""
    windows: List[Tuple[int, str]] = []
    try:
        import win32gui  # noqa: PLC0415
    except Exception:  # noqa: BLE001 - pywin32 может отсутствовать
        return windows

    def callback(hwnd, _extra) -> bool:
        if not win32gui.IsWindowVisible(hwnd):
            return True
        title = win32gui.GetWindowText(hwnd)
        if title.strip():
            windows.append((int(hwnd), title))
        return True

    try:
        win32gui.EnumWindows(callback, None)
    except Exception:  # noqa: BLE001
        pass
    windows.sort(key=lambda item: item[1].lower())
    return windows


class CaptureDialog(QDialog):
    """Выбор монитора или окна Windows и частоты захвата."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Захват экрана / окна")
        self.setMinimumWidth(540)

        form = QFormLayout(self)

        self.monitor_combo = QComboBox()
        screens = QGuiApplication.screens()
        for index, screen in enumerate(screens):
            geo = screen.geometry()
            self.monitor_combo.addItem(
                f"{index + 1}: {screen.name()} · {geo.width()}×{geo.height()}",
                index,
            )
        if not screens:
            self.monitor_combo.addItem("Монитор не найден", 0)

        self.window_combo = QComboBox()
        self.refresh_windows_btn = QPushButton("Обновить список окон")
        self.refresh_windows_btn.clicked.connect(self._reload_windows)

        self.fps_spin = QSpinBox()
        self.fps_spin.setRange(5, 60)
        self.fps_spin.setValue(30)
        self.fps_spin.setSuffix(" FPS")

        form.addRow("Монитор:", self.monitor_combo)
        form.addRow("Окно Windows:", self.window_combo)
        form.addRow("", self.refresh_windows_btn)
        form.addRow("Частота захвата:", self.fps_spin)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

        self._reload_windows()

    def _reload_windows(self) -> None:
        self.window_combo.clear()
        self.window_combo.addItem("— весь выбранный монитор —", None)
        for hwnd, title in _list_windows():
            self.window_combo.addItem(title[:100], hwnd)

    def settings(self) -> Tuple[int, Optional[int], int, str]:
        monitor = self.monitor_combo.currentData()
        monitor = int(monitor) if monitor is not None else 0
        hwnd = self.window_combo.currentData()
        title = self.window_combo.currentText() if hwnd is not None else ""
        return monitor, hwnd, self.fps_spin.value(), title
