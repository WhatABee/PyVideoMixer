"""Главное окно — пульт оператора PyVideoMixer."""

from __future__ import annotations

import ctypes
from typing import List, Optional, Tuple

from PySide6.QtCore import QEvent, QSignalBlocker, Qt, Signal, QByteArray
from PySide6.QtGui import QFont, QGuiApplication, QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QSlider,
    QVBoxLayout,
    QWidget,
    QSplitter,
)

from core.output_manager import OutputManager
from core.audio_overlay import AudioOverlayManager
from models.mixer_state import MixerState
from sources.base import BaseSource
from sources.pdf_source import PdfSource
from sources.screen_source import ScreenSource
from sources.video_source import VideoSource
from controllers.slideshow_controller import SlideshowController
from controllers.media_controller import MediaController
from controllers.mixer_controller import MixerController
from controllers.playback_controller import PlaybackController
from controllers.screen_controller import ScreenController
from ui.output_window import BlackOverlayWindow, OutputWindow, VideoOutputWindow
from ui.audio_overlay_widget import AudioOverlayPanel
from ui.dialogs import CaptureDialog, SettingsDialog
from core.external_player import ExternalPlayer
from ui.preview_widget import ScreenWidget
from ui.style import set_active_property
from version import APP_VERSION
from ui.panels import build_left_panel, build_center_panel, build_right_panel
from ui.panels.help_badges import set_help_badges_visible

class MainWindow(QMainWindow):
    """Операторский пульт: медиапул, Preview/Program и Master Controls."""

    @property
    def sources(self) -> List[BaseSource]:
        return self.state.sources

    @sources.setter
    def sources(self, value: List[BaseSource]) -> None:
        self.state.sources = value

    @property
    def preview_source(self) -> Optional[BaseSource]:
        return self.state.preview_source

    @preview_source.setter
    def preview_source(self, value: Optional[BaseSource]) -> None:
        self.state.preview_source = value

    @property
    def program_source(self) -> Optional[BaseSource]:
        return self.state.program_source

    @program_source.setter
    def program_source(self, value: Optional[BaseSource]) -> None:
        self.state.program_source = value

    @property
    def home_source(self) -> Optional[BaseSource]:
        return self.state.home_source

    @home_source.setter
    def home_source(self, value: Optional[BaseSource]) -> None:
        self.state.home_source = value

    @property
    def _output_active(self) -> bool:
        return self.state.output_active

    @_output_active.setter
    def _output_active(self, value: bool) -> None:
        self.state.output_active = value

    @property
    def _pause_incoming_after_transition(self) -> bool:
        return self.state.pause_incoming_after_transition

    @_pause_incoming_after_transition.setter
    def _pause_incoming_after_transition(self, value: bool) -> None:
        self.state.pause_incoming_after_transition = value

    @property
    def _preview_rendering(self) -> bool:
        return self.state.preview_rendering

    @_preview_rendering.setter
    def _preview_rendering(self, value: bool) -> None:
        self.state.preview_rendering = value

    @property
    def _program_rendering(self) -> bool:
        return self.state.program_rendering

    @_program_rendering.setter
    def _program_rendering(self, value: bool) -> None:
        self.state.program_rendering = value

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"PyVideoMixer v{APP_VERSION} — пульт оператора")
        self.resize(1400, 800)
        self.setMinimumSize(1120, 660)
        self.state = MixerState(self)

        self.output = OutputManager(self, fps=60, transition_ms=800)
        self.audio_manager = AudioOverlayManager(self)
        self.output_window = OutputWindow()
        self.video_output_window = VideoOutputWindow()
        self.black_overlay = BlackOverlayWindow()
        self.settings = SettingsDialog.load_settings()
        from ui.style import build_stylesheet
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_stylesheet(
                self.settings.get("theme", "dark"),
                self.settings.get("accent_color", "#2563eb"),
                self.settings.get("fade_color", "#0f766e"),
                self.settings.get("fade_pause_color", "#0d9488"),
                self.settings.get("cut_color", "#2563eb"),
                self.settings.get("cut_pause_color", "#1d4ed8"),
            ))
        self.output.set_video_output_mode(self.settings.get("video_output_mode", "qvideowidget"))
        self.external_player = ExternalPlayer(self.settings.get("external_player", ""))

        self._pdf_controls_source: Optional[PdfSource] = None
        self._pdf_page_label: Optional[QLabel] = None
        self._video_controls_source: Optional[VideoSource] = None
        self._video_play_btn: Optional[QPushButton] = None
        self._video_position_slider: Optional[QSlider] = None
        self._video_time_label: Optional[QLabel] = None
        self._video_mute_btn: Optional[QPushButton] = None
        self._video_volume_slider: Optional[QSlider] = None
        self._video_volume_label: Optional[QLabel] = None
        self._preview_play_btn: Optional[QPushButton] = None
        self._program_play_btn: Optional[QPushButton] = None
        self.media = MediaController(self)
        self.mixer = MixerController(self)
        self.playback = PlaybackController(self)
        self.screen_ctrl = ScreenController(self)
        self.slideshow = SlideshowController(self)

        self._build_ui()
        self._connect_signals()
        self._reload_shortcuts()
        self.audio_manager.volume_balance_changed.connect(self._on_audio_balance_changed)
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
        self._rebuild_dynamic_shortcuts()
        self._keep_windows_awake()
        self._refresh_screens()
        self.output.start()
        self._sync_master_state()
        self._sync_live_controls_enabled()
        self._refresh_captions()
        self._apply_slide_interval()
        self._sync_slide_panel()
        self._restore_layout_state()
        set_help_badges_visible(self, bool(self.settings.get("show_help_badges", True)))

    # ==================================================================
    # Построение интерфейса
    # ==================================================================
    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 8, 12, 8)
        root.setSpacing(8)
        header_row = QHBoxLayout()
        header = QLabel("PyVideoMixer · пульт оператора")
        header.setObjectName("headerLabel")
        header_row.addWidget(header)
        header_row.addStretch(1)
        self.customize_btn = QPushButton("✎ Кастомизация")
        self.customize_btn.setCheckable(True)
        self.settings_btn = QPushButton("⚙ Настройки")
        self.settings_btn.setToolTip("Настройки вывода видео и предпросмотра")
        header_row.addWidget(self.customize_btn)
        header_row.addWidget(self.settings_btn)
        root.addLayout(header_row)
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.left_panel = build_left_panel(self)
        self.center_panel = build_center_panel(self)
        self.right_panel = build_right_panel(self)
        for panel in (self.left_panel, self.center_panel, self.right_panel):
            self.main_splitter.addWidget(panel)
        self.main_splitter.setStretchFactor(1, 1)
        root.addWidget(self.main_splitter, 1)
        self.setCentralWidget(central)
        self.fps_label = QLabel("Предпросмотр: 0 FPS | Эфир: 0 FPS | Вывод: 0 FPS")
        self.statusBar().addPermanentWidget(self.fps_label)

    def _apply_customization_mode(self, enabled: bool) -> None:
        for bar in (self._left_custom_bar, self._center_custom_bar, self._right_custom_bar):
            bar.setVisible(enabled)
        for splitter in (self.main_splitter, self.left_splitter, self.screens_splitter, self.center_splitter, self.right_splitter):
            splitter.setHandleWidth(6 if enabled else 2)
        for group in getattr(self, "_button_groups", {}).values():
            group.set_enabled(enabled)
        self.customize_btn.setChecked(enabled)
        from ui.style import build_stylesheet
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_stylesheet(self.settings.get("theme", "dark"), self.settings.get("accent_color", "#2563eb"), self.settings.get("fade_color", "#0f766e"), self.settings.get("fade_pause_color", "#0d9488"), self.settings.get("cut_color", "#2563eb"), self.settings.get("cut_pause_color", "#1d4ed8"), customization=enabled))
        self.settings["customization_mode"] = enabled
        self._save_layout_state()

    def _move_column(self, widget: QWidget, delta: int) -> None:
        index = self.main_splitter.indexOf(widget)
        target = index + delta
        if index < 0 or target < 0 or target >= self.main_splitter.count():
            return
        self.main_splitter.insertWidget(target, widget)
        self._save_layout_state()

    def _swap_splitter_widgets(self, splitter: QSplitter) -> None:
        if splitter.count() != 2:
            return
        first, second = splitter.widget(0), splitter.widget(1)
        sizes = splitter.sizes()
        splitter.insertWidget(0, second)
        splitter.insertWidget(1, first)
        splitter.setSizes(list(reversed(sizes)))
        self._save_layout_state()

    def _save_layout_state(self) -> None:
        if not hasattr(self, "main_splitter"):
            return
        self.settings["column_order"] = [self.main_splitter.widget(i).objectName() for i in range(self.main_splitter.count())]
        self.settings["left_order"] = [self.left_splitter.widget(i).objectName() for i in range(self.left_splitter.count())]
        self.settings["screens_order"] = [self.screens_splitter.widget(i).objectName() for i in range(self.screens_splitter.count())]
        self.settings["right_order"] = [self.right_splitter.widget(i).objectName() for i in range(self.right_splitter.count())]
        self.settings["button_orders"] = {gid: group.current_order() for gid, group in getattr(self, "_button_groups", {}).items()}
        self.settings["splitter_states"] = {"main": self.main_splitter.saveState().toHex().data().decode("ascii"), "left": self.left_splitter.saveState().toHex().data().decode("ascii"), "screens": self.screens_splitter.saveState().toHex().data().decode("ascii"), "center": self.center_splitter.saveState().toHex().data().decode("ascii"), "right": self.right_splitter.saveState().toHex().data().decode("ascii")}
        import json
        SettingsDialog._settings_path().write_text(json.dumps(self.settings, ensure_ascii=False, indent=2), encoding="utf-8")

    def _restore_layout_state(self) -> None:
        for splitter, order in ((self.main_splitter, self.settings.get("column_order")), (self.left_splitter, self.settings.get("left_order")), (self.screens_splitter, self.settings.get("screens_order")), (self.right_splitter, self.settings.get("right_order"))):
            if isinstance(order, list) and all(isinstance(name, str) for name in order):
                widgets = {splitter.widget(i).objectName(): splitter.widget(i) for i in range(splitter.count())}
                if set(order) == set(widgets):
                    for index, name in enumerate(order):
                        splitter.insertWidget(index, widgets[name])
        states = self.settings.get("splitter_states", {})
        if not states.get("main"):
            self.main_splitter.setSizes([305, 790, 305])
        for name, splitter in (("main", self.main_splitter), ("left", self.left_splitter), ("screens", self.screens_splitter), ("center", self.center_splitter), ("right", self.right_splitter)):
            value = states.get(name)
            if value:
                splitter.restoreState(QByteArray.fromHex(value.encode("ascii")))
        button_orders = self.settings.get("button_orders", {})
        for gid, group in getattr(self, "_button_groups", {}).items():
            order = button_orders.get(gid)
            if isinstance(order, list) and all(isinstance(name, str) for name in order):
                group.apply_order(order)
        self._apply_customization_mode(bool(self.settings.get("customization_mode", False)))

    def reset_layout_state(self) -> None:
        for key in ("column_order", "left_order", "screens_order", "right_order", "splitter_states", "button_orders"):
            self.settings.pop(key, None)
        for group in getattr(self, "_button_groups", {}).values():
            group.apply_order([button.objectName() for button in group.buttons])
        self._save_layout_state()

    def _connect_signals(self) -> None:
        self.output.preview_frame.connect(self.preview_widget.set_image)
        self.output.program_frame.connect(self.program_widget.set_image)
        self.output.output_frame.connect(self.output_window.set_image)
        self.output.state_changed.connect(self._on_output_state_changed)
        self.output.transition_finished.connect(self._on_transition_finished)
        self.output.fps_updated.connect(self._on_fps_updated)
        self.settings_btn.clicked.connect(self._open_settings)
        self.customize_btn.toggled.connect(self._apply_customization_mode)

        self.media_list.currentItemChanged.connect(self._on_media_selected)
        self.media_list.model().rowsMoved.connect(self._on_media_rows_moved)
        self.media_list.files_dropped.connect(self._add_file_paths)
        self.add_files_btn.clicked.connect(self._add_files)
        self.add_folder_btn.clicked.connect(self._add_folder)
        self.add_capture_btn.clicked.connect(self._add_capture)
        self.remove_btn.clicked.connect(self._remove_selected)
        self.home_btn.clicked.connect(self._go_home)

        self.cut_btn.clicked.connect(lambda: self._cut(False))
        self.cut_pause_btn.clicked.connect(lambda: self._cut(True))
        self.fade_btn.clicked.connect(lambda: self._fade(False))
        self.fade_pause_btn.clicked.connect(lambda: self._fade(True))
        self._preview_play_btn.clicked.connect(
            lambda: self._toggle_slot_rendering("preview")
        )
        self._program_play_btn.clicked.connect(
            lambda: self._toggle_slot_rendering("program")
        )
        self.output.black_alpha_changed.connect(self._on_black_alpha_changed)

        self.freeze_btn.toggled.connect(self._on_freeze_toggled)
        self.black_btn.toggled.connect(self._on_black_toggled)
        self.ftb_duration.valueChanged.connect(
            lambda value: self.output.set_black_duration(round(value * 1000))
        )

        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        self.screen_combo.currentIndexChanged.connect(self._sync_native_output)
        self.fs_btn.clicked.connect(self._go_fullscreen)
        self.hide_btn.clicked.connect(self._hide_output)
        self.output_window.hidden_by_user.connect(self._hide_output)
        self.output_window.set_fill_mode(self.mode_combo.currentData() or "fit")
        settings = SettingsDialog.load_settings()
        preview_fps = max(1, int(settings.get("preview_fps", 12)))
        self.preview_widget.set_fps_limit(preview_fps)
        self.program_widget.set_fps_limit(preview_fps)

        self.slide_prev_btn.clicked.connect(self._slide_prev)
        self.slide_next_btn.clicked.connect(self._slide_next)
        self.slide_play_btn.clicked.connect(self._toggle_slideshow)
        self.slide_stop_btn.clicked.connect(self._stop_slideshow)
        self.slide_interval.valueChanged.connect(self._on_slide_interval_changed)
        self.slide_number.valueChanged.connect(self._on_slide_number_changed)

        app = QGuiApplication.instance()
        if app is not None:
            app.screenAdded.connect(self._refresh_screens)
            app.screenRemoved.connect(self._refresh_screens)

    def _reload_shortcuts(self) -> None:
        self._rebuild_dynamic_shortcuts()
        from ui.panels.right_panel import refresh_shortcuts_hint
        refresh_shortcuts_hint(self)

    def _rebuild_dynamic_shortcuts(self) -> None:
        for shortcut in getattr(self, "_shortcuts", []):
            shortcut.deleteLater()
        bindings = (
            ("cut_key", self._cut), ("cut_pause_key", lambda: self._cut(True)),
            ("fade_key", self._fade), ("fade_pause_key", lambda: self._fade(True)),
            ("video_play_pause_key", self.playback.toggle_active_video_play_pause),
            ("video_stop_key", self.playback.reset_active_video),
            ("freeze_key", self._toggle_freeze), ("black_key", self._toggle_black),
            ("home_key", self._go_home), ("next_slide_key", self._slide_next),
            ("prev_slide_key", self._slide_prev), ("_left", self._slide_prev),
            ("_right", self._slide_next),
        )
        self._shortcuts = []
        for key, handler in bindings:
            value = "Left" if key == "_left" else "Right" if key == "_right" else self.settings.get(key, "")
            if not value:
                continue
            shortcut = QShortcut(QKeySequence(value), self)
            shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
            shortcut.activated.connect(handler)
            self._shortcuts.append(shortcut)
        for index in range(1, 10):
            shortcut = QShortcut(QKeySequence(str(index)), self)
            shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
            shortcut.activated.connect(lambda index=index: self._select_source_by_shortcut(index))
            self._shortcuts.append(shortcut)

    # ==================================================================
    # Медиапул
    # ==================================================================
    def _add_files(self) -> int:
        return self.media.add_files()

    def _add_file_paths(self, paths: list[str]) -> int:
        return self.media.add_file_paths(paths)

    def _add_folder(self) -> None:
        self.media.add_folder()

    def _add_capture(self) -> None:
        self.media.add_capture()

    def _register_source(self, source: BaseSource) -> None:
        self.media.register_source(source)

    def _remove_selected(self) -> None:
        self.media.remove_selected()

    def _dispose_source(self, source: BaseSource) -> None:
        self.media.dispose_source(source)

    def _on_media_selected(
        self,
        current: Optional[QListWidgetItem],
        _previous: Optional[QListWidgetItem],
    ) -> None:
        source = current.data(Qt.ItemDataRole.UserRole) if current is not None else None
        self._set_preview(source)

    def _set_preview(self, source: Optional[BaseSource]) -> None:
        self.preview_source = source
        if source is None:
            self.preview_widget.set_image(None)
        self.output.set_preview(source)
        self.preview_widget.force_image(source.get_latest() if source is not None else None)
        self._sync_video_preview_states()
        self._refresh_captions()
        self._rebuild_source_controls()
        self._refresh_slide_target()
        self._sync_slot_play_buttons()

    def _select_source_by_shortcut(self, number: int) -> None:
        focus = QApplication.focusWidget()
        while focus is not None:
            if isinstance(focus, QAbstractSpinBox):
                return
            focus = focus.parentWidget()
        index = number - 1
        if index < 0 or index >= self.media_list.count():
            return
        self.media_list.setCurrentRow(index)

    def _on_media_rows_moved(self, *_args) -> None:
        self.media.on_rows_moved(*_args)

    def _update_item_text(self, source: BaseSource) -> None:
        self.media.update_item_text(source)

    def _find_item(self, source: BaseSource) -> Optional[QListWidgetItem]:
        return self.media.find_item(source)

    # ==================================================================
    #    # ==================================================================
    # Панель выбранного источника
    # ==================================================================
    @classmethod
    def _clear_layout(cls, layout) -> None:
        """Убирает виджеты из layout сразу, не дожидаясь deleteLater().

        takeAt() отвязывает элемент от layout, но виджет остается ребенком
        контейнера и продолжает рисоваться поверх новых элементов до тех пор,
        пока не выполнится deleteLater(). Поэтому старые виджеты сначала
        скрываем и отвязываем от родителя.
        """
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
                continue
            child_layout = item.layout()
            if child_layout is not None:
                cls._clear_layout(child_layout)
                child_layout.deleteLater()

    def _rebuild_source_controls(self) -> None:
        previous_video_source = self._video_controls_source
        if previous_video_source is not None:
            for signal, slot in (
                (previous_video_source.position_changed, self._on_video_position_changed),
                (previous_video_source.duration_changed, self._on_video_duration_changed),
                (previous_video_source.playback_state_changed, self._on_video_playback_state_changed),
            ):
                try:
                    signal.disconnect(slot)
                except (RuntimeError, TypeError):
                    pass
        self._clear_layout(self.source_layout)

        self._pdf_controls_source = None
        self._pdf_page_label = None
        self._video_controls_source = None
        self._video_play_btn = None
        self._video_position_slider = None
        self._video_time_label = None
        self._video_mute_btn = None
        self._video_volume_slider = None
        self._video_volume_label = None

        source = self.preview_source
        if source is None:
            self.source_layout.addWidget(QLabel("Источник не выбран"))
            return

        name = QLabel(source.name)
        name.setWordWrap(True)
        name.setStyleSheet("font-weight: 700; color: #ffffff;")
        self.source_layout.addWidget(name)

        home_btn = QPushButton("★ Домашний фон")
        home_btn.setCheckable(True)
        home_btn.setChecked(source is self.home_source)
        home_btn.setToolTip("Назначить или снять домашний фон")
        home_btn.toggled.connect(
            lambda checked, src=source: self._set_home_source(src, checked)
        )
        self.source_layout.addWidget(home_btn)

        kind = QLabel(f"Тип: {source.kind}")
        kind.setObjectName("mutedLabel")
        self.source_layout.addWidget(kind)

        if isinstance(source, PdfSource):
            self._pdf_controls_source = source
            self._pdf_page_label = QLabel(
                f"{source.page_index + 1} / {source.page_count or '…'}"
            )
            self._pdf_page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._pdf_page_label.setStyleSheet("font-size: 15px; font-weight: 700;")
            self.source_layout.addWidget(self._pdf_page_label)

            nav = QHBoxLayout()
            prev_btn = QPushButton("‹ Назад")
            next_btn = QPushButton("Вперёд ›")
            prev_btn.clicked.connect(
                lambda _checked=False, src=source: self._navigate_pdf(src, -1)
            )
            next_btn.clicked.connect(
                lambda _checked=False, src=source: self._navigate_pdf(src, 1)
            )
            nav.addWidget(prev_btn)
            nav.addWidget(next_btn)
            self.source_layout.addLayout(nav)
        elif isinstance(source, VideoSource):
            self._video_controls_source = source
            source.position_changed.connect(self._on_video_position_changed)
            source.duration_changed.connect(self._on_video_duration_changed)
            source.playback_state_changed.connect(self._on_video_playback_state_changed)

            video_buttons = QHBoxLayout()
            self._video_play_btn = QPushButton(
                "⏸ Пауза" if source.is_playing else "⏯ Старт"
            )
            self._video_play_btn.setEnabled(False)
            self._video_play_btn.setFont(QFont("Segoe UI Symbol"))
            self._sync_video_play_btn_enabled()
            self._video_play_btn.clicked.connect(source.toggle_play_pause)
            reset_btn = QPushButton("⏹ В начало")
            reset_btn.setFont(QFont("Segoe UI Symbol"))
            reset_btn.clicked.connect(source.reset_to_start)
            video_buttons.addWidget(self._video_play_btn)
            video_buttons.addWidget(reset_btn)
            self.source_layout.addLayout(video_buttons)

            seek_row = QHBoxLayout()
            self._video_position_slider = QSlider(Qt.Orientation.Horizontal)
            self._video_position_slider.setRange(0, source.duration_ms)
            self._video_position_slider.sliderMoved.connect(source.seek)
            self._video_time_label = QLabel("00:00 / 00:00")
            self._video_time_label.setMinimumWidth(92)
            self._video_time_label.setAlignment(Qt.AlignmentFlag.AlignRight)
            self._video_time_label.setText(
                f"00:00 / {self._format_video_time(source.duration_ms)}"
            )
            seek_row.addWidget(self._video_position_slider, 1)
            seek_row.addWidget(self._video_time_label)
            loop = QCheckBox("Loop")
            loop.setChecked(source.loop)
            loop.toggled.connect(source.set_loop)
            seek_row.addWidget(loop)
            self.source_layout.addLayout(seek_row)

            audio_row = QHBoxLayout()
            self._video_mute_btn = QPushButton("🔇" if source.muted else "🔊")
            self._video_mute_btn.setFont(QFont("Segoe UI Symbol"))
            self._video_mute_btn.setCheckable(True)
            self._video_mute_btn.setChecked(source.muted)
            self._video_mute_btn.setToolTip("Включить или выключить звук")
            self._video_mute_btn.toggled.connect(self._on_video_mute_toggled)
            self._video_volume_slider = QSlider(Qt.Orientation.Horizontal)
            self._video_volume_slider.setRange(0, 100)
            vol_pct = round(source.volume * 100)
            self._video_volume_slider.setValue(vol_pct)
            self._video_volume_slider.valueChanged.connect(
                lambda value, src=source: src.set_volume(value / 100.0)
            )
            self._video_volume_slider.valueChanged.connect(self._on_video_volume_changed)
            self._video_volume_label = QLabel(f"{vol_pct}%")
            self._video_volume_label.setMinimumWidth(38)
            audio_row.addWidget(self._video_mute_btn)
            audio_row.addWidget(self._video_volume_slider, 1)
            audio_row.addWidget(self._video_volume_label)
            self.source_layout.addLayout(audio_row)
        else:
            info = QLabel(source.info())
            info.setWordWrap(True)
            info.setStyleSheet("color:#8b95a3;")
            self.source_layout.addWidget(info)

        if not isinstance(source, ScreenSource):
            self.source_layout.addWidget(AudioOverlayPanel(source, self.audio_manager, self))
        self.source_layout.addStretch(1)

    def _on_audio_balance_changed(self, source, video_volume: float) -> None:
        self.playback.on_audio_balance_changed(source, video_volume)

    @staticmethod
    def _format_video_time(position_ms: int) -> str:
        return PlaybackController.format_video_time(position_ms)

    def _on_video_position_changed(self, position_ms: int) -> None:
        self.playback.on_video_position_changed(position_ms)

    def _on_video_duration_changed(self, duration_ms: int) -> None:
        self.playback.on_video_duration_changed(duration_ms)

    def _on_video_playback_state_changed(self, playing: bool) -> None:
        self.playback.on_video_playback_state_changed(playing)

    def _sync_video_play_btn_enabled(self) -> None:
        self.playback.sync_video_play_btn_enabled()

    def _toggle_slot_rendering(self, role: str) -> None:
        self.playback.toggle_slot_rendering(role)

    def _sync_video_preview_states(self) -> None:
        self.playback.sync_video_preview_states()

    def _sync_slot_play_buttons(self) -> None:
        self.playback.sync_slot_play_buttons()

    def _on_video_mute_toggled(self, muted: bool) -> None:
        self.playback.on_video_mute_toggled(muted)

    def _on_video_volume_changed(self, value: int) -> None:
        self.playback.on_video_volume_changed(value)

    def _set_home_source(self, source: BaseSource, checked: bool) -> None:
        self.home_source = source if checked else None
        for item_index in range(self.media_list.count()):
            item_source = self.media_list.item(item_index).data(Qt.ItemDataRole.UserRole)
            if item_source is not None:
                self._update_item_text(item_source)
        self._rebuild_source_controls()

    def _go_home(self) -> None:
        self.mixer.go_home()

    def _sync_live_controls_enabled(self) -> None:
        enabled = bool(self._output_active)
        tooltip = "" if enabled else "Сначала включите вывод на экран («На весь экран»)"
        for button in (
            self.cut_btn,
            self.cut_pause_btn,
            self.fade_btn,
            self.fade_pause_btn,
            self.freeze_btn,
            self.black_btn,
            self.home_btn,
        ):
            button.setEnabled(enabled)
            button.setToolTip(tooltip)
        self._sync_video_play_btn_enabled()

    def _keep_windows_awake(self) -> None:
        try:
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001 | 0x00000002)
        except Exception:
            pass

    # ==================================================================
    # Переходы и Master Controls
    # ==================================================================
    def _cut(self, pause_incoming: bool = False) -> None:
        self.mixer.cut(pause_incoming)

    def _fade(self, pause_incoming: bool = False) -> None:
        self.mixer.fade(pause_incoming)

    def _on_transition_finished(self, outgoing: object, incoming: object) -> None:
        self.mixer.on_transition_finished(outgoing, incoming)

    def _toggle_freeze(self) -> None:
        self.mixer.toggle_freeze()

    def _toggle_black(self) -> None:
        self.mixer.toggle_black()

    def _on_black_alpha_changed(self, alpha: float) -> None:
        self.mixer.on_black_alpha_changed(alpha)

    def _grab_live_program_frame(self) -> Optional[QImage]:
        return self.mixer.grab_live_program_frame()

    def _on_freeze_toggled(self, checked: bool) -> None:
        self.mixer.on_freeze_toggled(checked)

    def _on_black_toggled(self, checked: bool) -> None:
        self.mixer.on_black_toggled(checked)

    def _on_output_state_changed(self) -> None:
        self.mixer.on_output_state_changed()

    def _on_compositor_output_frame(self, image: QImage) -> None:
        self.mixer.on_compositor_output_frame(image)

    def _sync_native_output(self) -> None:
        self.mixer.sync_native_output()

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.settings = dialog.settings()
            self._reload_shortcuts()
            from ui.style import build_stylesheet
            app = QApplication.instance()
            if app is not None:
                app.setStyleSheet(build_stylesheet(
                self.settings.get("theme", "dark"),
                self.settings.get("accent_color", "#2563eb"),
                self.settings.get("fade_color", "#0f766e"),
                self.settings.get("fade_pause_color", "#0d9488"),
                self.settings.get("cut_color", "#2563eb"),
                self.settings.get("cut_pause_color", "#1d4ed8"),
            ))
            fps = int(self.settings.get("preview_fps", 12))
            self.output.set_idle_fps(fps)
            self.preview_widget.set_fps_limit(fps)
            self.program_widget.set_fps_limit(fps)
            for source in self.sources:
                if isinstance(source, VideoSource):
                    source.set_preview_fps(fps)
            self.output.set_video_output_mode(self.settings["video_output_mode"])
            self.external_player.executable = self.settings["external_player"]
            self._apply_customization_mode(bool(self.settings.get("customization_mode", False)))
            set_help_badges_visible(self, bool(self.settings.get("show_help_badges", True)))
            self._sync_native_output()

    def _sync_master_state(self) -> None:
        self._sync_master_button(self.freeze_btn, self.output.freeze_active)
        self._sync_master_button(self.black_btn, self.output.black_active)

        if self.output.black_active:
            text, color = "BLACK", "#ef4444"
        elif self.output.freeze_active:
            text, color = "FREEZE", "#f59e0b"
        else:
            text, color = "● ЭФИР", "#22c55e"
        self.state_label.setText(text)
        self.state_label.setStyleSheet(
            f"color: {color}; font-weight: 800; font-size: 15px;"
        )

    @staticmethod
    def _sync_master_button(button: QPushButton, active: bool) -> None:
        button.blockSignals(True)
        button.setChecked(active)
        button.blockSignals(False)
        set_active_property(button, active)

    def _refresh_captions(self) -> None:
        from shiboken6 import isValid

        preview = self.preview_source.name if self.preview_source is not None else "—"
        program = self.program_source.name if self.program_source is not None else "—"
        if isValid(self.preview_caption):
            if (
                self.preview_source is not None
                and self.preview_source is self.program_source
                and isinstance(self.preview_source, PdfSource)
                and self.preview_source.page_count > 0
            ):
                if self.preview_source.page_index + 1 < self.preview_source.page_count:
                    self.preview_caption.setText(
                        f"ПРЕДПРОСМОТР · След. слайд {self.preview_source.page_index + 2}/{self.preview_source.page_count} ({preview})"
                    )
                else:
                    self.preview_caption.setText(
                        f"ПРЕДПРОСМОТР · Конец презентации ({preview})"
                    )
            else:
                self.preview_caption.setText(f"ПРЕДПРОСМОТР · {preview}")
        if isValid(self.program_caption):
            self.program_caption.setText(f"ЭФИР · {program}")

    # ==================================================================
    # Слайд-шоу (PDF, PPTX и альбомы фото)
    # ==================================================================
    def _refresh_slide_target(self) -> None:
        self.slideshow.refresh_target()

    def _sync_slide_panel(self) -> None:
        self.slideshow.sync_panel()

    def _apply_slide_interval(self) -> None:
        self.slideshow.apply_interval()

    def _on_slide_interval_changed(self, value: float) -> None:
        self.slideshow.on_interval_changed(value)

    def _toggle_slideshow(self) -> None:
        self.slideshow.toggle()

    def _pause_slideshow(self) -> None:
        self.slideshow.pause()

    def _stop_slideshow(self) -> None:
        self.slideshow.stop()

    def _slide_prev(self) -> None:
        self.slideshow.prev()

    def _slide_next(self) -> None:
        self.slideshow.next()

    def _on_slide_number_changed(self, value: int) -> None:
        self.slideshow.on_number_changed(value)

    def _navigate_pdf(self, source, delta: int) -> None:
        self.slideshow.navigate_pdf(source, delta)

    def _on_slide_timer(self) -> None:
        self.slideshow.on_timer()

    def _on_pdf_page_changed(self, source, index: int, count: int) -> None:
        self.slideshow.on_page_changed(source, index, count)

    # ==================================================================
    # Вывод на монитор
    # ==================================================================
    def _refresh_screens(self, *_args) -> None:
        self.screen_ctrl.refresh_screens(*_args)

    def _go_fullscreen(self) -> None:
        self.screen_ctrl.go_fullscreen()

    def _hide_output(self) -> None:
        self.screen_ctrl.hide_output()

    def _on_mode_changed(self, index: int) -> None:
        self.screen_ctrl.on_mode_changed(index)

    # ==================================================================
    #    # ==================================================================
    # Прочее
    # ==================================================================
    def _on_fps_updated(self, current: float, average: float) -> None:
        self.fps_label.setText(
            f"Предпросмотр: {self.preview_widget.current_fps:.0f} FPS | "
            f"Эфир: {self.program_widget.current_fps:.0f} FPS | "
            f"Вывод: {current:.0f} FPS"
        )

    def _on_source_error(self, message: str) -> None:
        self.statusBar().showMessage(message, 10000)

    def moveEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().moveEvent(event)
        self.screen_ctrl.on_move_event()

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self.program_source is not None:
            answer = QMessageBox.question(
                self,
                "Подтверждение закрытия",
                "В эфире сейчас активен источник. Вы действительно хотите закрыть PyVideoMixer?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return

        try:
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
        except Exception:
            pass
        self._save_layout_state()
        self.slideshow.timer.stop()
        self.audio_manager.release_players()
        self.output.stop()
        self.black_overlay.hide()
        self.output_window.hide()
        for source in list(self.sources):
            try:
                source.stop()
            except Exception:  # noqa: BLE001
                pass
        self.sources.clear()
        self.output_window.close()
        self.video_output_window.close()
        self.black_overlay.close()
        super().closeEvent(event)
