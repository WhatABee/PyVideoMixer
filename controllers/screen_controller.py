from __future__ import annotations

from PySide6.QtCore import QObject
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QMessageBox


class ScreenController(QObject):
    def __init__(self, main_window) -> None:
        super().__init__(main_window)
        self.w = main_window
        self.screens_initialized = False
        self.last_control_screen = None

    def refresh_screens(self, *_args) -> None:
        combo = self.w.screen_combo
        current = combo.currentData()
        primary = QGuiApplication.primaryScreen()
        control_screen = self.w.screen() or primary
        self.last_control_screen = control_screen
        combo.blockSignals(True)
        combo.clear()
        screens = QGuiApplication.screens()
        for index, screen in enumerate(screens):
            if screen is control_screen:
                continue
            geo = screen.geometry()
            label = f"{index + 1}: {screen.name()} — {geo.width()}×{geo.height()}"
            if screen is primary:
                label += " — основной"
            combo.addItem(label, screen)
        if combo.count() == 0:
            combo.addItem("Нет отдельного монитора (выберите другой экран)", None)
            combo.setEnabled(False)
            self.w.fs_btn.setEnabled(False)
        else:
            combo.setEnabled(True)
            self.w.fs_btn.setEnabled(True)
        if current is not None:
            for index in range(combo.count()):
                if combo.itemData(index) is current:
                    combo.setCurrentIndex(index)
                    break
        combo.blockSignals(False)
        if not self.screens_initialized and combo.count():
            self.screens_initialized = True
            for index in range(combo.count()):
                screen = combo.itemData(index)
                if screen is not None and screen is not primary:
                    combo.setCurrentIndex(index)
                    break

    def go_fullscreen(self) -> None:
        screen = self.w.screen_combo.currentData()
        if screen is None or screen is (self.w.screen() or QGuiApplication.primaryScreen()):
            QMessageBox.information(self.w, "Нет отдельного монитора", "Полноэкранный вывод доступен на другом экране.")
            return
        self.w._output_active = True
        self.w._sync_live_controls_enabled()
        self.w.output_state_label.setText(f"Вывод: {screen.name()} — режим {self.w.mode_combo.currentText()}")
        self.w._sync_native_output()
        self.w.audio_manager.on_program_changed(self.w.program_source, self.w.output.freeze_active, self.w.output.black_active)

    def hide_output(self) -> None:
        self.w._output_active = False
        self.w.audio_manager.on_program_changed(None, False, False)
        self.w._sync_live_controls_enabled()
        self.w.black_overlay.hide()
        self.w.output_window.hide()
        self.w.video_output_window.hide()
        self.w.output.release_cached_frames()
        self.w.video_output_window._last_image = None
        if hasattr(self.w.program_source, "set_native_output"):
            self.w.program_source.set_native_output(None)
        self.w.output_state_label.setText("Вывод: скрыт")
        self.w._sync_native_output()

    def on_mode_changed(self, _index: int) -> None:
        mode = self.w.mode_combo.currentData() or "fit"
        self.w.video_output_window.set_fill_mode(mode)
        if self.w.video_output_window.isVisible():
            screen = self.w.screen_combo.currentData()
            name = screen.name() if screen is not None else "—"
            self.w.output_state_label.setText(f"Вывод: {name} — режим {self.w.mode_combo.currentText()}")

    def on_move_event(self) -> None:
        if not self.screens_initialized:
            return
        screen = self.w.screen()
        if screen is self.last_control_screen:
            return
        self.last_control_screen = screen
        previous_output = self.w.screen_combo.currentData()
        self.refresh_screens()
        if self.w._output_active and previous_output is screen:
            self.hide_output()
            self.w.statusBar().showMessage("Вывод скрыт: выбран основной экран", 5000)
