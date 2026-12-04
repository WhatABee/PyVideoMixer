"""Правая панель управления эфиром и вывода."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSplitter, QVBoxLayout, QWidget


def refresh_shortcuts_hint(w) -> None:
    labels = {
        "cut_key": "Резко", "cut_pause_key": "Резко (пауза)", "fade_key": "Плавно",
        "fade_pause_key": "Плавно (пауза)", "video_play_pause_key": "Видео Старт/Пауза",
        "video_stop_key": "Видео В начало", "freeze_key": "Заморозить", "black_key": "Чёрный экран",
        "home_key": "Домашний фон", "next_slide_key": "Слайд вперёд", "prev_slide_key": "Слайд назад",
    }
    lines = [f"{label}: {w.settings.get(key)}" for key, label in labels.items() if w.settings.get(key)]
    if hasattr(w, "shortcuts_hint_label"):
        w.shortcuts_hint_label.setText("Горячие клавиши:\n" + "\n".join(lines))


def _custom_bar(w: QWidget) -> QWidget:
    bar = QWidget()
    row = QHBoxLayout(bar)
    row.setContentsMargins(0, 0, 0, 0)
    left = QPushButton("◀")
    right = QPushButton("▶")
    swap = QPushButton("⇅ Поменять верх/низ")
    left.clicked.connect(lambda: w._move_column(w.right_panel, -1))
    right.clicked.connect(lambda: w._move_column(w.right_panel, 1))
    swap.clicked.connect(lambda: w._swap_splitter_widgets(w.right_splitter))
    row.addWidget(left)
    row.addWidget(right)
    row.addWidget(swap, 1)
    return bar


def build_right_panel(w) -> QWidget:
    panel = QWidget()
    panel.setMinimumWidth(295)
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    w._right_custom_bar = _custom_bar(w)
    w._right_custom_bar.setVisible(False)
    layout.addWidget(w._right_custom_bar)
    master_box = QGroupBox("УПРАВЛЕНИЕ ЭФИРОМ")
    master_layout = QVBoxLayout(master_box)
    w.state_label = QLabel("ЭФИР")
    w.state_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    master_layout.addWidget(w.state_label)
    w.freeze_btn = QPushButton("ЗАМОРОЗИТЬ (F)")
    w.freeze_btn.setObjectName("freezeButton")
    w.freeze_btn.setCheckable(True)
    w.freeze_btn.setMinimumHeight(62)
    master_buttons = QVBoxLayout()
    master_layout.addLayout(master_buttons)
    master_buttons.addWidget(w.freeze_btn)
    w.black_btn = QPushButton("ЧЁРНЫЙ ЭКРАН (B)")
    w.black_btn.setObjectName("blackButton")
    w.black_btn.setCheckable(True)
    w.black_btn.setMinimumHeight(62)
    master_buttons.addWidget(w.black_btn)
    w.home_btn = QPushButton("ДОМАШНИЙ ФОН (H)")
    w.home_btn.setObjectName("homeButton")
    w.home_btn.setMinimumHeight(62)
    master_buttons.addWidget(w.home_btn)
    from ui.panels.help_badges import attach_help_badge
    attach_help_badge(w, w.freeze_btn, "ЗАМОРОЗИТЬ (F): зафиксировать текущий кадр в эфире.")
    attach_help_badge(w, w.black_btn, "ЧЁРНЫЙ ЭКРАН (B): затемнить или скрыть изображение в эфире.")
    attach_help_badge(w, w.home_btn, "ДОМАШНИЙ ФОН (H): плавно вывести назначенный домашний источник.")
    from ui.panels.draggable_buttons import DraggableButtonGroup
    if not hasattr(w, "_button_groups"):
        w._button_groups = {}
    w._button_groups["master"] = DraggableButtonGroup(
        "master", master_buttons, [w.freeze_btn, w.black_btn, w.home_btn], w._save_layout_state
    )
    w.smooth_ftb = QCheckBox("Плавное затемнение")
    w.ftb_duration = QDoubleSpinBox()
    w.ftb_duration.setRange(0.1, 5.0)
    w.ftb_duration.setSingleStep(0.1)
    w.ftb_duration.setDecimals(1)
    w.ftb_duration.setValue(0.8)
    w.ftb_duration.setSuffix(" с")
    ftb_row = QHBoxLayout()
    ftb_row.addWidget(w.smooth_ftb)
    ftb_row.addWidget(w.ftb_duration)
    master_layout.addLayout(ftb_row)

    output_box = QGroupBox("ВЫВОД НА ЭКРАН")
    output_layout = QVBoxLayout(output_box)
    form = QFormLayout()
    w.screen_combo = QComboBox()
    w.screen_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    w.screen_combo.setMinimumContentsLength(10)
    w.screen_combo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
    w.mode_combo = QComboBox()
    w.mode_combo.addItem("По размеру · поля", "fit")
    w.mode_combo.addItem("Заполнить · обрезка", "fill")
    form.addRow("Монитор:", w.screen_combo)
    form.addRow("Кадр:", w.mode_combo)
    output_layout.addLayout(form)
    w.fs_btn = QPushButton("На весь экран")
    attach_help_badge(w, w.fs_btn, "На весь экран: включить вывод на выбранный второй монитор.")
    w.hide_btn = QPushButton("Скрыть вывод")
    output_layout.addWidget(w.fs_btn)
    output_layout.addWidget(w.hide_btn)
    w.output_state_label = QLabel("ВЫВОД: скрыт")
    w.output_state_label.setWordWrap(True)
    w.output_state_label.setObjectName("mutedLabel")
    output_layout.addWidget(w.output_state_label)
    hint = QLabel()
    w.shortcuts_hint_label = hint
    refresh_shortcuts_hint(w)
    hint.setObjectName("mutedLabel")
    hint.setWordWrap(True)
    lower = QWidget()
    lower_layout = QVBoxLayout(lower)
    lower_layout.setContentsMargins(0, 0, 0, 0)
    lower_layout.addWidget(output_box)
    lower_layout.addWidget(hint)
    lower_layout.addStretch(1)
    master_box.setObjectName("master_box")
    lower.setObjectName("lower_box")
    w.right_splitter = QSplitter(Qt.Orientation.Vertical)
    w.right_splitter.addWidget(master_box)
    w.right_splitter.addWidget(lower)
    w.right_splitter.setStretchFactor(0, 1)
    w.right_splitter.setStretchFactor(1, 1)
    layout.addWidget(w.right_splitter, 1)
    w.freeze_btn.setMinimumWidth(240)
    return panel
