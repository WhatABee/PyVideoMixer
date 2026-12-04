from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject
from PySide6.QtGui import QImage

from sources.video_source import VideoSource


class MixerController(QObject):
    def __init__(self, main_window) -> None:
        super().__init__(main_window)
        self.w = main_window

    def go_home(self) -> None:
        if not self.w.state.output_active:
            return
        if self.w.state.home_source is None or self.w.state.home_source is self.w.state.program_source:
            return
        self.w.media_list.setCurrentItem(self.w._find_item(self.w.state.home_source))
        self.fade()

    def cut(self, pause_incoming: bool = False) -> None:
        self.w._is_cut_transition = True
        self.w.state.pause_incoming_after_transition = bool(pause_incoming)
        if not self.w.state.output_active:
            return
        if self.w.state.preview_source is None:
            return
        target = self.w.state.preview_source
        self.w.state.program_source = target
        if isinstance(target, VideoSource):
            target.set_high_res_transition(True)
            target.set_muted(target.muted)
        self.w.output.cut()
        self.w.audio_manager.on_program_changed(self.w.state.program_source, self.w.output.freeze_active, self.w.output.black_active)
        self.w._sync_video_preview_states()
        self.w._refresh_captions()
        self.w._refresh_slide_target()
        self.w.preview_widget.force_image(target.get_latest() if target is not None else None)
        self.w.program_widget.force_image(target.get_latest() if target is not None else None)
        self.w._sync_slot_play_buttons()
        self.w._sync_video_play_btn_enabled()

    def fade(self, pause_incoming: bool = False) -> None:
        self.w._is_cut_transition = False
        self.w.state.pause_incoming_after_transition = bool(pause_incoming)
        if not self.w.state.output_active:
            return
        if self.w.state.preview_source is None or self.w.state.preview_source is self.w.state.program_source:
            return
        previous = self.w.state.program_source
        target = self.w.state.preview_source
        if isinstance(previous, VideoSource):
            previous.set_native_output(None)
            previous.set_high_res_transition(True)
        if isinstance(target, VideoSource):
            target.set_native_output(None)
            target.set_high_res_transition(True)
            target.set_muted(target.muted)
        live_frame = self.grab_live_program_frame()
        if live_frame is not None and not live_frame.isNull():
            self.w.output.set_last_content(live_frame)
        self.w.state.program_source = target
        self.w.output.fade(int(self.w.fade_duration.value() * 1000))
        self.w.audio_manager.on_program_changed(self.w.state.program_source, self.w.output.freeze_active, self.w.output.black_active)
        self.w._sync_video_preview_states()
        self.w._refresh_captions()
        self.w._refresh_slide_target()
        self.w.preview_widget.force_image(target.get_latest() if target is not None else None)
        self.w.program_widget.force_image(target.get_latest() if target is not None else None)
        self.w._sync_slot_play_buttons()
        self.w._sync_video_play_btn_enabled()

    def on_transition_finished(self, outgoing: object, incoming: object) -> None:
        if isinstance(outgoing, VideoSource) and outgoing is not incoming:
            outgoing.set_high_res_transition(False)
            outgoing.set_native_output(None)
            outgoing.reset_to_start()
        if not isinstance(incoming, VideoSource) and not self.w.output.freeze_active:
            self.w.video_output_window._last_image = None
        if isinstance(incoming, VideoSource) and incoming is self.w.state.program_source:
            incoming.set_high_res_transition(False)
            incoming.set_muted(incoming.muted)
            if self.w.output.freeze_active or self.w.state.pause_incoming_after_transition:
                incoming.pause(by_user=self.w.state.pause_incoming_after_transition)
                self.sync_native_output()
                if not self.w.output.freeze_active:
                    first_frame = incoming.grab_full_frame()
                    if first_frame is not None and not first_frame.isNull():
                        self.w.video_output_window.set_image(first_frame)
            else:
                incoming.user_paused = False
                incoming.play()
        self.w._sync_slot_play_buttons()
        self.w._sync_video_preview_states()
        self.w.preview_widget.force_image(incoming.get_latest() if incoming is not None else None)
        self.w.program_widget.force_image(incoming.get_latest() if incoming is not None else None)
        self.sync_native_output()

    def apply_output_zorder(self, native_video: bool, black_state: bool) -> None:
        if black_state:
            self.w.black_overlay.raise_()
            if self.w.video_output_window.isVisible():
                self.w.video_output_window.lower()
        elif native_video:
            self.w.output_window.lower()
            self.w.video_output_window.raise_()
        else:
            self.w.video_output_window.lower()
            self.w.output_window.raise_()

    def toggle_freeze(self) -> None:
        if not self.w.state.output_active:
            return
        self.w.freeze_btn.toggle()

    def toggle_black(self) -> None:
        if not self.w.state.output_active:
            return
        self.w.black_btn.toggle()

    def on_black_alpha_changed(self, alpha: float) -> None:
        screen = self.w.screen_combo.currentData()
        native_video = bool(
            self.w.state.output_active
            and self.w.settings.get("video_output_mode") != "external"
            and isinstance(self.w.state.program_source, VideoSource)
        )
        if native_video and alpha > 0.001:
            self.w.black_overlay.set_alpha(alpha, screen)
        else:
            self.w.black_overlay.hide()
            if alpha <= 0.001:
                black_state = self.w.output.black_active or self.w.output.black_anim_active
                self.apply_output_zorder(
                    native_video=bool(native_video and not black_state and not self.w.output.freeze_active and not self.w.output.fade_active),
                    black_state=black_state,
                )
            elif native_video:
                self.w.video_output_window.raise_()
            else:
                self.w.output_window.raise_()

    def grab_live_program_frame(self) -> Optional[QImage]:
        if self.w.output.freeze_active and self.w.output.freeze_frame is not None:
            return self.w.output.freeze_frame.copy()
        source = self.w.state.program_source
        grab_full_frame = getattr(source, "grab_full_frame", None)
        if callable(grab_full_frame):
            image = grab_full_frame()
            if image is not None and not image.isNull():
                return image
        return self.w.output.last_content

    def on_freeze_toggled(self, checked: bool) -> None:
        snapshot = self.grab_live_program_frame() if checked else None
        self.w.output.set_freeze(checked, snapshot)
        self.sync_native_output()
        self.w.audio_manager.on_program_changed(self.w.state.program_source, checked, self.w.output.black_active)

    def on_black_toggled(self, checked: bool) -> None:
        smooth = self.w.smooth_ftb.isChecked()
        snapshot = self.grab_live_program_frame() if smooth else None
        self.w.output.set_black(
            checked,
            smooth=smooth,
            duration_ms=round(self.w.ftb_duration.value() * 1000),
        )
        if smooth and snapshot is not None and not snapshot.isNull():
            self.w.output.set_black_snapshot(snapshot)
        self.sync_native_output()
        self.w.audio_manager.on_program_changed(self.w.state.program_source, self.w.output.freeze_active, checked)

    def on_output_state_changed(self) -> None:
        self.w._sync_master_state()
        visual_state = (
            self.w.state.output_active,
            self.w.state.program_source,
            self.w.output.black_active,
            self.w.output.black_anim_active,
            self.w.output.freeze_active,
            self.w.output.fade_active,
            self.w.screen_combo.currentData(),
        )
        if visual_state != getattr(self.w, "_last_output_visual_state", None):
            self.w._last_output_visual_state = visual_state
            self.sync_native_output()

    def on_compositor_output_frame(self, image: QImage) -> None:
        if not self.w.state.output_active:
            return
        if (
            isinstance(self.w.state.program_source, VideoSource)
            and not self.w.output.black_active
            and not self.w.output.black_anim_active
            and not self.w.output.freeze_active
            and not self.w.output.fade_active
        ):
            return
        self.w.video_output_window.set_image(image)

    def sync_native_output(self) -> None:
        fps = int(self.w.settings.get("preview_fps", 12))
        self.w.output.set_idle_fps(fps)
        if not getattr(self.w, "_compositor_output_connected", False):
            self.w.output.output_frame.connect(self.w._on_compositor_output_frame)
            self.w.video_output_window.hidden_by_user.connect(self.w._hide_output)
            self.w._compositor_output_connected = True
        source = self.w.state.program_source
        for video_source in self.w.sources:
            if isinstance(video_source, VideoSource):
                video_source.set_preview_fps(fps)
        external = self.w.settings.get("video_output_mode") == "external"
        screen = self.w.screen_combo.currentData()
        screen_size = screen.size() if screen is not None else None
        target_size = self.w.output.set_output_resolution(
            self.w.settings.get("output_resolution", "auto"), screen_size
        )
        self.w.video_output_window.set_target_resolution(target_size)
        black_state = self.w.output.black_active or self.w.output.black_anim_active
        if external:
            if isinstance(source, VideoSource) and self.w.state.output_active:
                source.set_native_output(None)
                source.pause()
                self.w.external_player.play(source.path, screen)
            else:
                self.w.external_player.stop()
            self.w.output_window.hide()
            self.w.video_output_window.hide()
            self.w.black_overlay.hide()
        else:
            self.w.external_player.stop()
            self.w.output_window.hide()
            self.w.black_overlay.hide()
            if self.w.state.output_active:
                if screen is not None:
                    if (not self.w.video_output_window.isVisible()
                            or getattr(self.w, "_video_output_screen", None) != screen):
                        self.w.video_output_window.show_on_screen(screen, raise_window=False)
                        self.w._video_output_screen = screen
                elif not self.w.video_output_window.isVisible():
                    self.w.video_output_window.show()
                if isinstance(source, VideoSource):
                    if (not self.w.output.fade_active
                            and not self.w.output.freeze_active
                            and not black_state):
                        source.set_native_output(self.w.video_output_window)
                    else:
                        source.set_native_output(None)
                    source.set_high_res_transition(False)
                    if self.w.output.freeze_active:
                        source.pause()
                    elif (not self.w.output.fade_active
                          and not source.is_playing
                          and not source.user_paused):
                        source.play()
                else:
                    frame = source.get_latest() if source is not None else None
                    if not self.w.output.freeze_active and not self.w.output.fade_active:
                        self.w.video_output_window.set_image(frame)
                if black_state:
                    self.w.black_overlay.set_alpha(self.w.output.black_alpha, screen)
                    self.w.black_overlay.raise_()
                else:
                    self.w.black_overlay.hide()
            else:
                self.w.video_output_window.hide()
                self.w.black_overlay.hide()
                if isinstance(source, VideoSource):
                    source.set_native_output(None)
