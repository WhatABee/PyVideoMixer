"""Левая панель медиапула и выбранного источника."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QGroupBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSplitter, QVBoxLayout, QWidget, QListWidget


class MediaListWidget(QListWidget):
    files_dropped = Signal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls() and any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event) -> None:
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            self.files_dropped.emit(paths)
            event.acceptProposedAction()
        else:
            super().dropEvent(event)


def _custom_bar(w: QWidget) -> QWidget:
    bar = QWidget()
    row = QHBoxLayout(bar)
    row.setContentsMargins(0, 0, 0, 0)
    left = QPushButton("◀")
    right = QPushButton("▶")
    swap = QPushButton("⇅ Поменять верх/низ")
    left.clicked.connect(lambda: w._move_column(w.left_panel, -1))
    right.clicked.connect(lambda: w._move_column(w.left_panel, 1))
    swap.clicked.connect(lambda: w._swap_splitter_widgets(w.left_splitter))
    row.addWidget(left)
    row.addWidget(right)
    row.addWidget(swap, 1)
    return bar


def build_left_panel(w) -> QWidget:
    panel = QWidget()
    panel.setMinimumWidth(295)
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    w._left_custom_bar = _custom_bar(w)
    w._left_custom_bar.setVisible(False)
    layout.addWidget(w._left_custom_bar)

    w.media_box = QGroupBox("МЕДИАПУЛ")
    media_layout = QVBoxLayout(w.media_box)
    w.media_list = MediaListWidget()
    w.media_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
    w.media_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    w.media_list.setWordWrap(True)
    media_layout.addWidget(w.media_list, 1)
    add_grid = QGridLayout()
    add_grid.setHorizontalSpacing(4)
    add_grid.setVerticalSpacing(4)
    add_grid.setColumnStretch(0, 1)
    add_grid.setColumnStretch(1, 1)
    w.add_files_btn = QPushButton("Добавить файлы…")
    w.add_folder_btn = QPushButton("Папка фото…")
    w.add_capture_btn = QPushButton("Захват экрана…")
    w.remove_btn = QPushButton("Удалить выбранный")
    for button in (w.add_files_btn, w.add_folder_btn, w.add_capture_btn, w.remove_btn):
        button.setObjectName("mediaPoolButton")
        button.setFixedHeight(30)
    add_grid.addWidget(w.add_files_btn, 0, 0)
    add_grid.addWidget(w.add_folder_btn, 0, 1)
    add_grid.addWidget(w.add_capture_btn, 1, 0)
    add_grid.addWidget(w.remove_btn, 1, 1)
    media_layout.addLayout(add_grid)
    from ui.panels.draggable_buttons import DraggableButtonGroup
    if not hasattr(w, "_button_groups"):
        w._button_groups = {}
    w._button_groups["media_pool"] = DraggableButtonGroup(
        "media_pool", add_grid, [w.add_files_btn, w.add_folder_btn, w.add_capture_btn, w.remove_btn], w._save_layout_state
    )

    w.source_box = QGroupBox("ВЫБРАННЫЙ ИСТОЧНИК")
    w.source_layout = QVBoxLayout(w.source_box)
    w.source_layout.addWidget(QLabel("Источник не выбран"))
    w.media_box.setObjectName("media_box")
    w.source_box.setObjectName("source_box")
    w.left_splitter = QSplitter(Qt.Orientation.Vertical)
    w.left_splitter.addWidget(w.media_box)
    w.left_splitter.addWidget(w.source_box)
    w.left_splitter.setStretchFactor(0, 3)
    w.left_splitter.setStretchFactor(1, 1)
    layout.addWidget(w.left_splitter, 1)
    return panel
