"""Вкладка настройки горячих клавиш пульта."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QFormLayout, QHBoxLayout, QPushButton, QWidget


DEFAULT_KEYBINDS: dict[str, str] = {
    "cut_key": "Space",
    "cut_pause_key": "",
    "fade_key": "Return",
    "fade_pause_key": "",
    "video_play_pause_key": "",
    "video_stop_key": "",
    "freeze_key": "F",
    "black_key": "B",
    "home_key": "H",
    "next_slide_key": "PgDown",
    "prev_slide_key": "PgUp",
}

_LABELS = {
    "cut_key": "Резко", "cut_pause_key": "Резко (пауза)", "fade_key": "Плавно",
    "fade_pause_key": "Плавно (пауза)", "video_play_pause_key": "Видео Старт/Пауза",
    "video_stop_key": "Видео В начало", "freeze_key": "Заморозить", "black_key": "Чёрный экран",
    "home_key": "Домашний фон", "next_slide_key": "Слайд вперёд", "prev_slide_key": "Слайд назад",
}


class _KeyCaptureButton(QPushButton):
    def __init__(self, value: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self._sequence = QKeySequence(value)
        self._waiting = False
        self._update_text()

    def _update_text(self) -> None:
        text = self._sequence.toString(QKeySequence.SequenceFormat.PortableText)
        self.setText(text or "Не назначено")

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MouseButton.LeftButton:
            self._waiting = True
            self.setChecked(True)
            self.setText("Нажмите любую клавишу…")
            self.setFocus()
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if not self._waiting:
            super().keyPressEvent(event)
            return
        if event.key() == Qt.Key.Key_Escape:
            self._waiting = False
            self.setChecked(False)
            self._update_text()
            self.clearFocus()
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Shift, Qt.Key.Key_Control, Qt.Key.Key_Alt, Qt.Key.Key_Meta):
            event.accept()
            return
        self._sequence = QKeySequence(event.keyCombination())
        self._waiting = False
        self.setChecked(False)
        self._update_text()
        self.clearFocus()
        event.accept()

    def value(self) -> str:
        return self._sequence.toString(QKeySequence.SequenceFormat.PortableText)

    def clear(self) -> None:
        self._sequence = QKeySequence()
        self._waiting = False
        self.setChecked(False)
        self._update_text()


class KeybindsTab(QWidget):
    def __init__(self, data: dict[str, str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        values = {**DEFAULT_KEYBINDS, **(data or {})}
        self._edits: dict[str, _KeyCaptureButton] = {}
        form = QFormLayout(self)
        for key, label in _LABELS.items():
            edit = _KeyCaptureButton(str(values.get(key, "")))
            clear = QPushButton("✕")
            clear.setFixedWidth(30)
            clear.setToolTip("Очистить сочетание")
            clear.clicked.connect(edit.clear)
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.addWidget(edit)
            row_layout.addWidget(clear)
            self._edits[key] = edit
            form.addRow(label + ":", row)
        reset = QPushButton("Сбросить все клавиши по умолчанию")
        reset.clicked.connect(self._reset_defaults)
        form.addRow("", reset)

    def _reset_defaults(self) -> None:
        for key, edit in self._edits.items():
            edit._sequence = QKeySequence(DEFAULT_KEYBINDS[key])
            edit._update_text()

    def values(self) -> dict[str, str]:
        return {key: edit.value() for key, edit in self._edits.items()}
