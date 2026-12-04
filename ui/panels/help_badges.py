from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QLabel, QPushButton, QToolTip


class _HelpBadge(QLabel):
    def __init__(self, button: QPushButton, help_text: str) -> None:
        super().__init__("?", button)
        self._button = button
        self._help_text = help_text
        self.setFixedSize(16, 16)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(
            "QLabel { background-color: rgba(100, 116, 139, 195); "
            "color: #f8fafc; border: 1px solid #94a3b8; border-radius: 8px; "
            "font-size: 10px; font-weight: 700; } "
            "QLabel:hover { background-color: #3b82f6; border-color: #ffffff; }"
        )
        button.installEventFilter(self)
        self.installEventFilter(self)
        self._reposition()
        self.show()

    def _reposition(self) -> None:
        self.move(max(2, self._button.width() - 19), 3)

    def eventFilter(self, watched, event) -> bool:
        if watched is self._button and event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self._reposition()
        if watched is self and event.type() in (
            QEvent.Type.MouseButtonPress,
            QEvent.Type.MouseButtonRelease,
        ):
            QToolTip.showText(QCursor.pos(), self._help_text, self)
            return True
        return super().eventFilter(watched, event)

    def enterEvent(self, event) -> None:
        QToolTip.showText(QCursor.pos(), self._help_text, self)
        super().enterEvent(event)


def attach_help_badge(w, button: QPushButton, help_text: str) -> None:
    badge = _HelpBadge(button, help_text)
    if not hasattr(w, "_help_badges"):
        w._help_badges = []
    w._help_badges.append(badge)


def set_help_badges_visible(w, visible: bool) -> None:
    for badge in getattr(w, "_help_badges", []):
        badge.setVisible(bool(visible))
