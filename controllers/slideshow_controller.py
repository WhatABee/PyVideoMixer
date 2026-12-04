from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject, QSignalBlocker, QTimer

from sources.pdf_source import PdfSource
from sources.pptx_source import PptxSource
from ui.style import set_active_property


class SlideshowController(QObject):
    def __init__(self, main_window) -> None:
        super().__init__(main_window)
        self.w = main_window
        self.source: Optional[PdfSource] = None
        self.role = ""
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.on_timer)

    def refresh_target(self) -> None:
        program_pdf = self.w.program_source if isinstance(self.w.program_source, PdfSource) else None
        preview_pdf = self.w.preview_source if isinstance(self.w.preview_source, PdfSource) else None
        if program_pdf is not None:
            target, role = program_pdf, "PROGRAM"
        elif preview_pdf is not None:
            target, role = preview_pdf, "PREVIEW"
        else:
            target, role = None, ""
        if target is not self.source:
            self.timer.stop()
            self.source = target
        self.role = role
        self.sync_panel()

    def sync_panel(self) -> None:
        target = self.source
        active = target is not None and target.page_count > 0
        count = target.page_count if target is not None else 0
        index = target.page_index if active else 0
        playing = self.timer.isActive()
        self.w.slide_prev_btn.setEnabled(active and index > 0)
        self.w.slide_next_btn.setEnabled(active and index < count - 1)
        self.w.slide_play_btn.setEnabled(active and count > 1)
        self.w.slide_stop_btn.setEnabled(active)
        self.w.slide_number.setEnabled(active)
        blocker = QSignalBlocker(self.w.slide_number)
        self.w.slide_number.setRange(1, max(1, count))
        self.w.slide_number.setValue(index + 1 if active else 1)
        blocker.unblock()
        self.w.slide_total_label.setText(f"/ {count}" if count else "/ —")
        if target is None:
            self.w.slide_target_label.setText(
                "Презентация или альбом не выбраны · добавьте PDF/PPTX "
                "или папку фото, либо выберите источник в Preview"
            )
        else:
            role = f" · {self.role}" if self.role else ""
            self.w.slide_target_label.setText(f"Слайд-шоу: {target.name}{role}")
        self.w.slide_play_btn.setText("⏸ Пауза" if playing else "⏯ Старт")
        set_active_property(self.w.slide_play_btn, playing)

    def apply_interval(self) -> None:
        self.timer.setInterval(max(500, int(round(self.w.slide_interval.value() * 1000))))

    def on_interval_changed(self, _value: float) -> None:
        self.apply_interval()
        if self.timer.isActive():
            self.timer.start()

    def toggle(self) -> None:
        if self.timer.isActive():
            self.pause()
            return
        target = self.source
        if target is None or target.page_count <= 1:
            self.sync_panel()
            return
        if target.is_last_page:
            target.first_page()
        self.apply_interval()
        self.timer.start()
        self.sync_panel()

    def pause(self) -> None:
        self.timer.stop()
        self.sync_panel()

    def stop(self) -> None:
        target = self.source
        self.pause()
        if target is not None and target.page_count > 0 and not target.is_first_page:
            target.restart() if isinstance(target, PptxSource) else target.first_page()
        self.sync_panel()

    def on_timer(self) -> None:
        target = self.source
        if target is None or target.page_count <= 1:
            self.pause()
            return
        if target.is_last_page:
            self.pause()
        else:
            target.next_page()
            self.sync_panel()

    def prev(self) -> None:
        self.pause()
        self.navigate_pdf(self.source, -1)

    def next(self) -> None:
        self.pause()
        self.navigate_pdf(self.source, 1)

    def on_number_changed(self, value: int) -> None:
        target = self.source
        if target is not None and target.page_count > 0:
            target.go_to_page(value - 1)
            self.sync_panel()

    def navigate_pdf(self, source, delta: int) -> None:
        if isinstance(source, PdfSource):
            source.go_to_page(max(0, min(source.page_count - 1, source.page_index + delta)))
            self.sync_panel()

    def on_page_changed(self, source, index: int, count: int) -> None:
        from shiboken6 import isValid

        pdf_label = getattr(self.w, "_pdf_page_label", None)
        if (
            source is getattr(self.w, "_pdf_controls_source", None)
            and pdf_label is not None
            and isValid(pdf_label)
        ):
            pdf_label.setText(f"{index + 1} / {count or '…'}")
        if source is self.source:
            self.sync_panel()
        self.w._refresh_captions()
