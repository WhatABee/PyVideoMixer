from typing import Callable

from PySide6.QtCore import QObject, QEvent, QPoint, Qt
from PySide6.QtWidgets import QBoxLayout, QGridLayout, QPushButton


class DraggableButtonGroup(QObject):
    def __init__(
        self,
        group_id: str,
        layout: QBoxLayout | QGridLayout,
        buttons: list[QPushButton],
        on_order_changed: Callable[[], None],
    ) -> None:
        super().__init__()
        self.group_id = group_id
        self.layout = layout
        self.buttons = list(buttons)
        self.on_order_changed = on_order_changed
        self._enabled = False
        self._pressed_button: QPushButton | None = None
        self._press_pos = QPoint()
        self._dragging = False
        for index, button in enumerate(self.buttons):
            if not button.objectName():
                button.setObjectName(f"{group_id}Button{index}")
            button.installEventFilter(self)

    @property
    def enabled(self) -> bool:
        return self._enabled

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        if not enabled:
            self._pressed_button = None
            self._dragging = False

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if not self._enabled or watched not in self.buttons:
            return super().eventFilter(watched, event)
        button = watched
        if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            self._pressed_button = button
            self._press_pos = event.globalPosition().toPoint()
            self._dragging = False
        elif event.type() == QEvent.Type.MouseMove and self._pressed_button is button:
            position = event.globalPosition().toPoint()
            if not self._dragging and (position - self._press_pos).manhattanLength() > 6:
                self._dragging = True
            if self._dragging:
                self._move_button(button, position)
        elif event.type() == QEvent.Type.MouseButtonRelease and self._pressed_button is button:
            dragging = self._dragging
            self._pressed_button = None
            self._dragging = False
            if dragging:
                return True
        return super().eventFilter(watched, event)

    def _move_button(self, button: QPushButton, global_pos: QPoint) -> None:
        if isinstance(self.layout, QGridLayout):
            target = self._grid_target(global_pos)
            if target is None:
                return
            current = self._grid_index(button)
            if current == target:
                return
            ordered = self._ordered_buttons()
            ordered.remove(button)
            ordered.insert(target, button)
            self._apply_buttons(ordered)
        else:
            widget = self.layout.parentWidget()
            if widget is None:
                return
            local_pos = widget.mapFromGlobal(global_pos)
            target = self._box_target(local_pos)
            ordered = self._ordered_buttons()
            current = ordered.index(button)
            if current == target:
                return
            ordered.pop(current)
            ordered.insert(target, button)
            self._apply_buttons(ordered)
        self.on_order_changed()

    def _box_target(self, local_pos: QPoint) -> int:
        for index, button in enumerate(self._ordered_buttons()):
            center = button.geometry().center()
            if local_pos.x() < center.x() if self.layout.direction() in (
                QBoxLayout.Direction.LeftToRight,
                QBoxLayout.Direction.RightToLeft,
            ) else local_pos.y() < center.y():
                return index
        return len(self.buttons) - 1

    def _grid_target(self, global_pos: QPoint) -> int | None:
        widget = self.layout.parentWidget()
        if widget is None:
            return None
        local_pos = widget.mapFromGlobal(global_pos)
        cells = []
        for row in range(2):
            for column in range(2):
                rect = self.layout.cellRect(row, column)
                if rect.isValid():
                    cells.append((rect.center(), row * 2 + column))
        if not cells:
            return None
        return min(cells, key=lambda item: (local_pos - item[0]).manhattanLength())[1]

    def _grid_index(self, button: QPushButton) -> int:
        index = self._ordered_buttons().index(button)
        return index

    def _ordered_buttons(self) -> list[QPushButton]:
        return [
            item.widget()
            for item in (self.layout.itemAt(index) for index in range(self.layout.count()))
            if isinstance(item.widget(), QPushButton) and item.widget() in self.buttons
        ]

    def _apply_buttons(self, buttons: list[QPushButton]) -> None:
        while self.layout.count():
            self.layout.takeAt(0)
        if isinstance(self.layout, QGridLayout):
            for index, button in enumerate(buttons):
                self.layout.addWidget(button, index // 2, index % 2)
        else:
            for button in buttons:
                self.layout.addWidget(button)

    def current_order(self) -> list[str]:
        return [button.objectName() for button in self._ordered_buttons()]

    def apply_order(self, order: list[str]) -> None:
        by_name = {button.objectName(): button for button in self.buttons}
        if set(order) != set(by_name) or len(order) != len(by_name):
            return
        self._apply_buttons([by_name[name] for name in order])
