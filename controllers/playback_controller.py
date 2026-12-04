from __future__ import annotations

from PySide6.QtCore import QObject, QSignalBlocker

from sources.video_source import VideoSource


class PlaybackController(QObject):
    def __init__(self, main_window) -> None:
        super().__init__(main_window)
        self.w = main_window

    def on_audio_balance_changed(self, source, video_volume: float) -> None:
        if source is not self.w._video_controls_source or self.w._video_volume_slider is None:
            return
        vol_pct = round(video_volume * 100)
        with QSignalBlocker(self.w._video_volume_slider):
            self.w._video_volume_slider.setValue(vol_pct)
        if self.w._video_volume_label is not None:
            self.w._video_volume_label.setText(f"{vol_pct}%")

    @staticmethod
    def format_video_time(position_ms: int) -> str:
        seconds = max(0, int(position_ms) // 1000)
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    def on_video_position_changed(self, position_ms: int) -> None:
        source = self.w._video_controls_source
        if source is None or self.w._video_position_slider is None:
            return
        with QSignalBlocker(self.w._video_position_slider):
            self.w._video_position_slider.setValue(position_ms)
        duration = source._duration_ms
        if self.w._video_time_label is not None:
            self.w._video_time_label.setText(
                f"{self.format_video_time(position_ms)} / "
                f"{self.format_video_time(duration)}"
            )

    def on_video_duration_changed(self, duration_ms: int) -> None:
        source = self.w._video_controls_source
        if source is None or self.w._video_position_slider is None:
            return
        source._duration_ms = max(0, int(duration_ms))
        self.w._video_position_slider.setRange(0, source._duration_ms)
        self.on_video_position_changed(0)

    def on_video_playback_state_changed(self, playing: bool) -> None:
        if self.w._video_play_btn is not None:
            self.w._video_play_btn.setText("⏸ Пауза" if playing else "▶ Старт")
        self.sync_video_play_btn_enabled()
        self.sync_slot_play_buttons()
        self.w.audio_manager.on_program_changed(
            self.w.program_source,
            self.w.output.freeze_active,
            self.w.output.black_active,
        )

    def sync_video_play_btn_enabled(self) -> None:
        if self.w._video_play_btn is not None:
            can_play = bool(
                self.w._output_active
                and self.w._video_controls_source is not None
                and self.w._video_controls_source is self.w.program_source
            )
            self.w._video_play_btn.setEnabled(can_play)

    def toggle_slot_rendering(self, role: str) -> None:
        if role == "preview":
            self.w._preview_rendering = not self.w._preview_rendering
            enabled = self.w._preview_rendering
            widget = self.w.preview_widget
            button = self.w._preview_play_btn
        else:
            self.w._program_rendering = not self.w._program_rendering
            enabled = self.w._program_rendering
            widget = self.w.program_widget
            button = self.w._program_play_btn
        widget.set_rendering_enabled(enabled)
        if button is not None:
            button.setText("⏸ Пауза" if enabled else "▶ Старт")
        self.sync_video_preview_states()

    def sync_video_preview_states(self) -> None:
        for src in self.w.sources:
            if isinstance(src, VideoSource):
                src.set_preview_enabled(
                    (src is self.w.preview_source and self.w._preview_rendering)
                    or (src is self.w.program_source and self.w._program_rendering)
                )

    def sync_slot_play_buttons(self) -> None:
        for button, source, rendering in (
            (self.w._preview_play_btn, self.w.preview_source, self.w._preview_rendering),
            (self.w._program_play_btn, self.w.program_source, self.w._program_rendering),
        ):
            if button is None:
                continue
            is_video = isinstance(source, VideoSource)
            button.setVisible(is_video)
            if is_video:
                button.setText("⏸ Пауза" if rendering else "▶ Старт")

    def toggle_active_video_play_pause(self) -> None:
        source = self.w.program_source if isinstance(self.w.program_source, VideoSource) else self.w._video_controls_source
        if isinstance(source, VideoSource) and self.w.state.output_active:
            source.toggle_play_pause()

    def reset_active_video(self) -> None:
        source = self.w.program_source if isinstance(self.w.program_source, VideoSource) else self.w._video_controls_source
        if isinstance(source, VideoSource):
            source.reset_to_start()

    def on_video_mute_toggled(self, muted: bool) -> None:
        source = self.w._video_controls_source
        if source is not None:
            source.set_muted(muted)
        if self.w._video_mute_btn is not None:
            self.w._video_mute_btn.setText("🔇" if muted else "🔊")

    def on_video_volume_changed(self, value: int) -> None:
        if self.w._video_volume_label is not None:
            self.w._video_volume_label.setText(f"{value}%")
