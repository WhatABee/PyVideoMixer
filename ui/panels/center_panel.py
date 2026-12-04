"""Центральная панель экранов и слайд-шоу."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QDoubleSpinBox, QGroupBox, QHBoxLayout, QLabel, QPushButton, QSpinBox, QSplitter, QVBoxLayout, QWidget


def _custom_bar(w: QWidget) -> QWidget:
    bar = QWidget()
    row = QHBoxLayout(bar)
    row.setContentsMargins(0, 0, 0, 0)
    left = QPushButton("◀")
    right = QPushButton("▶")
    swap = QPushButton("⇅ Поменять экраны")
    left.clicked.connect(lambda: w._move_column(w.center_panel, -1))
    right.clicked.connect(lambda: w._move_column(w.center_panel, 1))
    swap.clicked.connect(lambda: w._swap_splitter_widgets(w.screens_splitter))
    row.addWidget(left)
    row.addWidget(right)
    row.addWidget(swap, 1)
    return bar


def build_slide_panel(w) -> QGroupBox:
    box = QGroupBox("СЛАЙД-ШОУ")
    layout = QVBoxLayout(box)
    layout.setSpacing(6)
    w.slide_target_label = QLabel("Презентация или альбом не выбраны · добавьте PDF, PPTX или папку фото")
    w.slide_target_label.setObjectName("mutedLabel")
    w.slide_target_label.setWordWrap(True)
    layout.addWidget(w.slide_target_label)
    buttons = QHBoxLayout()
    w.slide_prev_btn = QPushButton("◀")
    w.slide_prev_btn.setToolTip("Предыдущий слайд (←)")
    w.slide_prev_btn.setFixedSize(46, 34)
    w.slide_next_btn = QPushButton("▶")
    w.slide_next_btn.setToolTip("Следующий слайд (→)")
    w.slide_next_btn.setFixedSize(46, 34)
    w.slide_play_btn = QPushButton("⏯ Старт")
    w.slide_play_btn.setObjectName("slidePlayButton")
    w.slide_play_btn.setMinimumSize(118, 34)
    w.slide_stop_btn = QPushButton("⏹ В начало")
    w.slide_stop_btn.setObjectName("slideStopButton")
    w.slide_stop_btn.setMinimumSize(112, 34)
    for button in (w.slide_prev_btn, w.slide_next_btn, w.slide_play_btn, w.slide_stop_btn):
        buttons.addWidget(button)
    buttons.addStretch(1)
    layout.addLayout(buttons)
    from ui.panels.draggable_buttons import DraggableButtonGroup
    if not hasattr(w, "_button_groups"):
        w._button_groups = {}
    w._button_groups["slideshow"] = DraggableButtonGroup(
        "slideshow", buttons, [w.slide_prev_btn, w.slide_next_btn, w.slide_play_btn, w.slide_stop_btn], w._save_layout_state
    )
    counter = QHBoxLayout()
    counter.addWidget(QLabel("Интервал:"))
    w.slide_interval = QDoubleSpinBox()
    w.slide_interval.setRange(0.5, 600.0)
    w.slide_interval.setSingleStep(0.5)
    w.slide_interval.setDecimals(1)
    w.slide_interval.setValue(5.0)
    w.slide_interval.setSuffix(" с")
    w.slide_interval.setFixedWidth(90)
    counter.addWidget(w.slide_interval)
    counter.addSpacing(12)
    counter.addWidget(QLabel("Слайд"))
    w.slide_number = QSpinBox()
    w.slide_number.setRange(1, 1)
    w.slide_number.setFixedWidth(72)
    w.slide_number.setAlignment(Qt.AlignmentFlag.AlignCenter)
    w.slide_number.setKeyboardTracking(False)
    counter.addWidget(w.slide_number)
    w.slide_total_label = QLabel("/ —")
    w.slide_total_label.setObjectName("mutedLabel")
    counter.addWidget(w.slide_total_label)
    counter.addStretch(1)
    layout.addLayout(counter)
    return box


def build_center_panel(w) -> QWidget:
    panel = QWidget()
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    w._center_custom_bar = _custom_bar(w)
    w._center_custom_bar.setVisible(False)
    layout.addWidget(w._center_custom_bar)

    preview_box = QGroupBox()
    preview_layout = QVBoxLayout(preview_box)
    preview_header = QHBoxLayout()
    preview_title = QLabel("ПРЕДПРОСМОТР")
    preview_title.setObjectName("sourceTitleLabel")
    w._preview_play_btn = QPushButton("⏸ Пауза")
    w._preview_play_btn.setFont(QFont("Segoe UI Symbol"))
    w._preview_play_btn.setFixedHeight(23)
    w._preview_play_btn.setStyleSheet("padding: 0 6px;")
    w._preview_play_btn.setVisible(False)
    preview_header.addWidget(preview_title)
    preview_header.addStretch(1)
    preview_header.addWidget(w._preview_play_btn)
    preview_layout.addLayout(preview_header)
    from ui.preview_widget import ScreenWidget
    w.preview_widget = ScreenWidget()
    w.preview_caption = QLabel("ПРЕДПРОСМОТР · —")
    w.preview_caption.setObjectName("mutedLabel")
    preview_layout.addWidget(w.preview_widget, 1)
    preview_layout.addWidget(w.preview_caption)

    program_box = QGroupBox()
    program_layout = QVBoxLayout(program_box)
    program_header = QHBoxLayout()
    program_title = QLabel("ЭФИР")
    program_title.setObjectName("sourceTitleLabel")
    w._program_play_btn = QPushButton("⏸ Пауза")
    w._program_play_btn.setFont(QFont("Segoe UI Symbol"))
    w._program_play_btn.setFixedHeight(23)
    w._program_play_btn.setStyleSheet("padding: 0 6px;")
    w._program_play_btn.setVisible(False)
    program_header.addWidget(program_title)
    program_header.addStretch(1)
    program_header.addWidget(w._program_play_btn)
    program_layout.addLayout(program_header)
    w.program_widget = ScreenWidget()
    w.program_caption = QLabel("ЭФИР · —")
    w.program_caption.setObjectName("mutedLabel")
    program_layout.addWidget(w.program_widget, 1)
    program_layout.addWidget(w.program_caption)

    preview_box.setObjectName("preview_box")
    program_box.setObjectName("program_box")
    w.screens_splitter = QSplitter(Qt.Orientation.Horizontal)
    w.screens_splitter.addWidget(preview_box)
    w.screens_splitter.addWidget(program_box)
    w.screens_splitter.setStretchFactor(0, 1)
    w.screens_splitter.setStretchFactor(1, 1)
    w.media_box.installEventFilter(w)
    controls = QHBoxLayout()
    controls.addWidget(QLabel("Плавность:"))
    w.fade_duration = QDoubleSpinBox()
    w.fade_duration.setRange(0.1, 5.0)
    w.fade_duration.setSingleStep(0.1)
    w.fade_duration.setDecimals(1)
    w.fade_duration.setValue(0.8)
    w.fade_duration.setSuffix(" с")
    controls.addWidget(w.fade_duration)
    transition_buttons = QHBoxLayout()
    w.fade_btn = QPushButton("ПЛАВНО")
    w.fade_btn.setObjectName("fadeButton")
    w.fade_btn.setMinimumSize(115, 52)
    w.fade_pause_btn = QPushButton("ПЛАВНО\n(пауза)")
    w.fade_pause_btn.setObjectName("fadePauseButton")
    w.fade_pause_btn.setMinimumSize(115, 52)
    w.cut_btn = QPushButton("РЕЗКО")
    w.cut_btn.setObjectName("cutButton")
    w.cut_btn.setMinimumSize(130, 52)
    w.cut_pause_btn = QPushButton("РЕЗКО\n(пауза)")
    w.cut_pause_btn.setObjectName("cutPauseButton")
    w.cut_pause_btn.setMinimumSize(130, 52)
    from ui.panels.help_badges import attach_help_badge
    attach_help_badge(w, w.fade_btn, "ПЛАВНО: мягкий переход от текущего изображения к выбранному в Preview.")
    attach_help_badge(w, w.fade_pause_btn, "ПЛАВНО (пауза): мягкий переход и пауза входящего видео после перехода.")
    attach_help_badge(w, w.cut_btn, "РЕЗКО: мгновенно вывести выбранный источник из Preview в эфир.")
    attach_help_badge(w, w.cut_pause_btn, "РЕЗКО (пауза): мгновенно вывести источник и поставить входящее видео на паузу.")
    for button in (w.fade_btn, w.fade_pause_btn, w.cut_btn, w.cut_pause_btn):
        transition_buttons.addWidget(button)
    controls.addLayout(transition_buttons, 1)
    from ui.panels.draggable_buttons import DraggableButtonGroup
    if not hasattr(w, "_button_groups"):
        w._button_groups = {}
    w._button_groups["transitions"] = DraggableButtonGroup(
        "transitions", transition_buttons, [w.fade_btn, w.fade_pause_btn, w.cut_btn, w.cut_pause_btn], w._save_layout_state
    )
    upper = QWidget()
    upper_layout = QVBoxLayout(upper)
    upper_layout.setContentsMargins(0, 0, 0, 0)
    upper_layout.addWidget(w.screens_splitter, 1)
    upper_layout.addLayout(controls)
    w.center_splitter = QSplitter(Qt.Orientation.Vertical)
    w.center_splitter.addWidget(upper)
    w.center_splitter.addWidget(build_slide_panel(w))
    w.center_splitter.setStretchFactor(0, 3)
    w.center_splitter.setStretchFactor(1, 1)
    layout.addWidget(w.center_splitter, 1)
    return panel


_build_slide_panel = build_slide_panel
