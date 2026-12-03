"""Диалог настроек вывода видео и дизайна пульта."""

from __future__ import annotations

import json
import shutil
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urlunsplit

from PySide6.QtCore import QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QKeySequence
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QWidget, QKeySequenceEdit

from core.audio_overlay import AudioOverlayManager


APP_VERSION = "1.9"
GITHUB_RELEASES_URL = urlunsplit(("https", "github.com", "/WhatABee/PyVideoMixer/releases", "", ""))
GITHUB_RELEASES_API = GITHUB_RELEASES_URL.replace("github.", "api.github.", 1).replace("/WhatABee/", "/repos/WhatABee/", 1) + "?per_page=5"

_COLOR_PRESETS = ("#2563eb", "#0f766e", "#7c3aed", "#15803d", "#ea580c", "#dc2626", "#db2777")


class _UpdateCheckWorker(QThread):
    finished_check = Signal(bool, str, str, str)

    def run(self) -> None:
        try:
            request = urllib.request.Request(
                GITHUB_RELEASES_API,
                headers={"User-Agent": "PyVideoMixer-Updater"},
            )
            with urllib.request.urlopen(request, timeout=6) as response:
                releases = json.loads(response.read().decode("utf-8"))
            published = [r for r in releases if isinstance(r, dict) and not r.get("draft")]
            if not published:
                self.finished_check.emit(True, f"v{APP_VERSION}", GITHUB_RELEASES_URL, "no_releases")
                return
            release = published[0]
            latest_tag = str(release.get("tag_name", ""))
            download_url = next(
                (
                    str(asset.get("browser_download_url", ""))
                    for asset in release.get("assets", [])
                    if isinstance(asset, dict)
                    and str(asset.get("name", "")).lower().endswith(".zip")
                    and asset.get("browser_download_url")
                ),
                str(release.get("html_url", "")) or GITHUB_RELEASES_URL,
            )
            self.finished_check.emit(True, latest_tag, download_url, "")
        except Exception as error:
            self.finished_check.emit(False, "", "", str(error))


def _create_color_picker_row(initial_hex: str) -> tuple[QWidget, QLineEdit]:
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    buttons = []
    for color in _COLOR_PRESETS:
        button = QPushButton()
        button.setFixedSize(24, 24)
        button.setStyleSheet(f"background-color: {color}; border: 1px solid #64748b; border-radius: 3px;")
        buttons.append((color, button))
        layout.addWidget(button)

    input_field = QLineEdit(initial_hex)
    input_field.setMaximumWidth(130)
    input_field.setPlaceholderText("#hex / rgb")
    layout.addWidget(input_field)

    from ui.style import _normalize_hex_color

    def update_active_cube(text: str = "") -> None:
        current = _normalize_hex_color(text)
        for color, button in buttons:
            border = "2px solid #ffffff" if current == color else "1px solid #64748b"
            button.setStyleSheet(
                f"background-color: {color}; border: {border}; border-radius: 3px;"
            )

    for color, button in buttons:
        button.clicked.connect(lambda _checked=False, value=color: input_field.setText(value))
    input_field.textChanged.connect(update_active_cube)
    update_active_cube(input_field.text())
    return row, input_field


class SettingsDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Настройки — PyVideoMixer v1.9")
        self.setMinimumWidth(520)
        self._path = self._settings_path()
        data = self._load()
        form = QFormLayout(self)
        self.mode = QComboBox()
        self.mode.addItem("Аппаратный плеер (QVideoWidget — рекомендуется)", "qvideowidget")
        self.mode.addItem("Внешний плеер (запасной)", "external")
        self.mode.setCurrentIndex(max(0, self.mode.findData(data.get("video_output_mode", "qvideowidget"))))
        self.player = QLineEdit(data.get("external_player", "") or self._discover())
        browse = QDialogButtonBox(QDialogButtonBox.StandardButton.Apply)
        browse.button(QDialogButtonBox.StandardButton.Apply).setText("Обзор...")
        browse.clicked.connect(self._browse)
        self.preview_fps = QSpinBox()
        self.preview_fps.setRange(1, 60)
        self.preview_fps.setValue(int(data.get("preview_fps", 12)))
        self.preview_fps.setSuffix(" FPS")
        form.addRow("Режим вывода видео:", self.mode)
        form.addRow("Внешний плеер:", self.player)
        form.addRow("", browse)
        form.addRow("Лимит предпросмотра:", self.preview_fps)

        form.addRow(QLabel("Аудиодорожки"))
        clear_audio_cache = QPushButton("Очистить кэш аудиодорожек")
        def clear_audio_cache_clicked() -> None:
            parent = self.parent()
            manager = getattr(parent, "audio_manager", None)
            if manager is not None:
                manager.clear_all_cache()
            else:
                AudioOverlayManager.clear_all_cache()
        clear_audio_cache.clicked.connect(clear_audio_cache_clicked)
        form.addRow("", clear_audio_cache)

        form.addRow(QLabel("Дизайн"))
        self.theme_combo = QComboBox()
        for label, value in (("Тёмная", "dark"), ("Светлая", "light"), ("Система", "system")):
            self.theme_combo.addItem(label, value)
        self.theme_combo.setCurrentIndex(max(0, self.theme_combo.findData(data.get("theme", "dark"))))
        form.addRow("Тема:", self.theme_combo)
        self.customization_check = QCheckBox("Режим кастомизации интерфейса (изменение размеров и порядка блоков)")
        self.customization_check.setChecked(data.get("customization_mode", False))
        form.addRow("", self.customization_check)
        reset_layout_btn = QPushButton("Сбросить раскладку по умолчанию")
        reset_layout_btn.clicked.connect(self._reset_layout)
        form.addRow("", reset_layout_btn)

        self.accent_preset = QComboBox()
        presets = (("Синий (#2563eb)", "#2563eb"), ("Бирюзовый (#0f766e)", "#0f766e"), ("Фиолетовый (#7c3aed)", "#7c3aed"), ("Изумрудный (#15803d)", "#15803d"), ("Оранжевый (#ea580c)", "#ea580c"), ("Свой HEX / RGB", "custom"))
        for label, value in presets:
            self.accent_preset.addItem(label, value)
        accent = data.get("accent_color", "#2563eb")
        preset_index = self.accent_preset.findData(accent.lower())
        self.accent_preset.setCurrentIndex(preset_index if preset_index >= 0 else self.accent_preset.findData("custom"))
        self.accent_input = QLineEdit(accent)
        self.accent_input.setPlaceholderText("#2563eb или 37, 99, 235")
        self.accent_preview = QLabel("   ")
        self.accent_preview.setFixedWidth(28)
        self._update_accent_preview()
        accent_row = QWidget()
        from PySide6.QtWidgets import QHBoxLayout
        accent_layout = QHBoxLayout(accent_row)
        accent_layout.setContentsMargins(0, 0, 0, 0)
        accent_layout.addWidget(self.accent_input, 1)
        accent_layout.addWidget(self.accent_preview)
        form.addRow("Акцентный цвет:", self.accent_preset)
        form.addRow("Свой цвет:", accent_row)
        color_defaults = (
            ("Цвет (Плавно):", "fade_color", "#0f766e"),
            ("Цвет (Плавно (пауза)):", "fade_pause_color", "#0d9488"),
            ("Цвет (Резко):", "cut_color", "#2563eb"),
            ("Цвет (Резко (пауза)):", "cut_pause_color", "#1d4ed8"),
        )
        for label, name, default in color_defaults:
            row, field = _create_color_picker_row(data.get(name, default))
            setattr(self, f"{name}_input", field)
            form.addRow(label, row)
        self.accent_preset.currentIndexChanged.connect(self._on_accent_preset_changed)
        self.accent_input.textChanged.connect(self._update_accent_preview)

        form.addRow(QLabel("Управление слайдами (кликер / клавиши)"))
        self.next_slide_edit = QKeySequenceEdit(QKeySequence(data.get("next_slide_key", "PgDown")))
        self.prev_slide_edit = QKeySequenceEdit(QKeySequence(data.get("prev_slide_key", "PgUp")))
        reset_keys_btn = QPushButton("Сбросить на PgDown / PgUp")
        reset_keys_btn.clicked.connect(lambda: (
            self.next_slide_edit.setKeySequence(QKeySequence("PgDown")),
            self.prev_slide_edit.setKeySequence(QKeySequence("PgUp")),
        ))
        form.addRow("Слайд вперёд:", self.next_slide_edit)
        form.addRow("Слайд назад:", self.prev_slide_edit)
        form.addRow("", reset_keys_btn)

        form.addRow(QLabel("Обновления"))
        self.check_update_btn = QPushButton("Проверить обновления")
        self.update_status_label = QLabel(f"Текущая версия: v{APP_VERSION}")
        self.check_update_btn.clicked.connect(self._check_updates)
        form.addRow("Статус:", self.update_status_label)
        form.addRow("", self.check_update_btn)
        self._update_worker = None

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("ОК")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    @staticmethod
    def _settings_path() -> Path:
        if getattr(sys, "frozen", False):
            return Path(sys.executable).resolve().parent / "settings.json"
        return Path(__file__).resolve().parent.parent.parent / "settings.json"

    @staticmethod
    def _discover() -> str:
        return shutil.which("mpv") or shutil.which("vlc") or ""

    def _load(self) -> dict:
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _reset_layout(self) -> None:
        parent = self.parent()
        if parent is not None and hasattr(parent, "reset_layout_state"):
            parent.reset_layout_state()
        else:
            data = self._load()
            for key in ("column_order", "left_order", "screens_order", "right_order", "splitter_states"):
                data.pop(key, None)
            self._path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        QMessageBox.information(self, "Раскладка", "Раскладка сброшена по умолчанию.")

    def _on_accent_preset_changed(self, _index: int) -> None:
        value = self.accent_preset.currentData()
        if value and value != "custom":
            self.accent_input.setText(value)

    def _update_accent_preview(self, _text: str = "") -> None:
        from ui.style import _normalize_hex_color
        color = _normalize_hex_color(self.accent_input.text())
        self.accent_preview.setStyleSheet(f"background-color: {color}; border: 1px solid #64748b;")

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите внешний плеер",
            "",
            "Исполняемые файлы (*.exe);;Все файлы (*)",
            options=QFileDialog.Option.DontUseNativeDialog,
        )
        if path:
            self.player.setText(path)

    def _check_updates(self) -> None:
        if self._update_worker is not None and self._update_worker.isRunning():
            return
        self.check_update_btn.setEnabled(False)
        self.update_status_label.setText("Проверка обновлений...")
        self._update_worker = _UpdateCheckWorker(self)
        self._update_worker.finished_check.connect(self._on_updates_checked)
        self._update_worker.finished.connect(lambda: self.check_update_btn.setEnabled(True))
        self._update_worker.start()

    @staticmethod
    def _version_tuple(value: str) -> tuple[int, ...]:
        value = value.lstrip("vV")
        parts = []
        for part in value.split("."):
            digits = "".join(character for character in part if character.isdigit())
            parts.append(int(digits or 0))
        return tuple(parts or [0])

    def _on_updates_checked(self, ok: bool, latest_tag: str, download_url: str, error_msg: str) -> None:
        if not ok:
            self.update_status_label.setText(f"Ошибка проверки: {error_msg}")
            return
        if error_msg == "no_releases":
            self.update_status_label.setText(f"Релизов пока нет (текущая: v{APP_VERSION})")
            if QMessageBox.question(
                self,
                "Обновления",
                "Релизов пока нет. Открыть страницу релизов?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            ) == QMessageBox.StandardButton.Yes:
                QDesktopServices.openUrl(QUrl(GITHUB_RELEASES_URL))
            return
        if self._version_tuple(latest_tag) > self._version_tuple(APP_VERSION):
            self.update_status_label.setText(f"Доступна новая версия: {latest_tag}")
            if QMessageBox.question(
                self,
                "Доступно обновление",
                f"Доступна версия {latest_tag}. Открыть ссылку скачивания?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            ) == QMessageBox.StandardButton.Yes:
                QDesktopServices.openUrl(QUrl(download_url))
        else:
            self.update_status_label.setText(f"У вас актуальная версия ({latest_tag})")

    def _stop_update_worker(self) -> None:
        worker = self._update_worker
        if worker is not None and worker.isRunning():
            worker.requestInterruption()
            worker.quit()
            worker.wait(1000)
        self._update_worker = None

    def settings(self) -> dict:
        from ui.style import _normalize_hex_color
        return {
            "video_output_mode": self.mode.currentData(),
            "external_player": self.player.text().strip(),
            "preview_fps": self.preview_fps.value(),
            "theme": self.theme_combo.currentData(),
            "customization_mode": self.customization_check.isChecked(),
            "accent_color": _normalize_hex_color(self.accent_input.text()),
            "fade_color": _normalize_hex_color(self.fade_color_input.text(), "#0f766e"),
            "fade_pause_color": _normalize_hex_color(self.fade_pause_color_input.text(), "#0d9488"),
            "cut_color": _normalize_hex_color(self.cut_color_input.text()),
            "cut_pause_color": _normalize_hex_color(self.cut_pause_color_input.text(), "#1d4ed8"),
            "next_slide_key": self.next_slide_edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText) or "PgDown",
            "prev_slide_key": self.prev_slide_edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText) or "PgUp",
        }

    def accept(self) -> None:
        self._stop_update_worker()
        self._path.write_text(json.dumps(self.settings(), ensure_ascii=False, indent=2), encoding="utf-8")
        super().accept()

    def reject(self) -> None:
        self._stop_update_worker()
        super().reject()

    @classmethod
    def load_settings(cls) -> dict:
        path = cls._settings_path()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
        defaults = {"video_output_mode": "qvideowidget", "external_player": cls._discover(), "preview_fps": 12, "theme": "dark", "accent_color": "#2563eb", "fade_color": "#0f766e", "fade_pause_color": "#0d9488", "cut_color": "#2563eb", "cut_pause_color": "#1d4ed8", "next_slide_key": "PgDown", "prev_slide_key": "PgUp", "customization_mode": False}
        return {**defaults, **data}
