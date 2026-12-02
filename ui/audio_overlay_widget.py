from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics, QPainter
from PySide6.QtWidgets import (
    QFileDialog,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from core.audio_overlay import AudioOverlayManager, AudioTrackPlayer


class ElidedLabel(QLabel):
    def __init__(self, text: str, parent=None) -> None:
        super().__init__(parent)
        self._full_text = text
        self.setText(text)

    def paintEvent(self, event) -> None:
        if self._full_text:
            painter = QPainter(self)
            metrics = QFontMetrics(self.font())
            text = metrics.elidedText(
                self._full_text,
                Qt.TextElideMode.ElideRight,
                max(0, self.width()),
            )
            painter.drawText(self.rect(), self.alignment(), text)
            painter.end()
        else:
            super().paintEvent(event)


class AudioOverlayPanel(QWidget):
    def __init__(self, source, manager: AudioOverlayManager, parent=None) -> None:
        super().__init__(parent)
        self.source = source
        self.manager = manager
        self._connections = []
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 6, 0, 0)
        self.layout.setSpacing(4)

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFixedHeight(1)
        separator.setStyleSheet(
            "background-color: #475569; border: none; margin: 4px 0;"
        )
        self.layout.addWidget(separator)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._tracks_widget = QWidget()
        self._tracks_layout = QVBoxLayout(self._tracks_widget)
        self._tracks_layout.setContentsMargins(0, 0, 0, 0)
        self._tracks_layout.setSpacing(4)
        self._tracks_layout.addStretch(1)
        self._scroll.setWidget(self._tracks_widget)
        self.layout.addWidget(self._scroll, 1)

        self._add_button = QPushButton("+ Аудио")
        self._add_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._add_button.clicked.connect(self._add)
        self.layout.addWidget(self._add_button)

        self.manager.tracks_changed.connect(self._tracks_changed)
        self.destroyed.connect(self._cleanup)
        self._rebuild()

    def _tracks_changed(self, source) -> None:
        if isValid(self) and (source is None or source is self.source):
            self._rebuild()

    def _add(self) -> None:
        if not isValid(self):
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите аудиодорожку",
            "",
            "Аудио (*.mp3 *.wav *.ogg *.flac *.m4a *.aac)",
            options=QFileDialog.Option.DontUseNativeDialog,
        )
        if path and isValid(self):
            self.manager.add_track(self.source, path)

    def _rebuild(self) -> None:
        if not isValid(self) or not isValid(self._tracks_widget):
            return
        for signal, slot in self._connections:
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        self._connections.clear()
        while self._tracks_layout.count() > 1:
            item = self._tracks_layout.takeAt(0)
            if item.widget():
                widget = item.widget()
                if isValid(widget):
                    widget.hide()
                    widget.setParent(None)
                    widget.deleteLater()
            elif item.layout():
                self._delete_layout(item.layout())
        for track in self.manager.attach_tracks_to_source(self.source):
            if isValid(self):
                self._add_track_card(track)

    def _delete_layout(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            if item.widget() and isValid(item.widget()):
                item.widget().deleteLater()
            elif item.layout():
                self._delete_layout(item.layout())

    def _add_track_card(self, track: AudioTrackPlayer) -> None:
        if not isValid(self):
            return
        card = QFrame()
        card.setFrameShape(QFrame.Shape.StyledPanel)
        card.setStyleSheet(
            "QFrame { border: 1px solid #475569; border-radius: 4px; padding: 6px; }"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(6, 6, 6, 6)
        card_layout.setSpacing(3)

        row1 = QHBoxLayout()
        play = QPushButton("⏸" if track.is_playing else "▶")
        stop = QPushButton("⏹")
        name = ElidedLabel(Path(track.path).name)
        name.setToolTip(track.path)
        name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        loop = QCheckBox("Loop")
        loop.setChecked(track.loop)
        remove = QPushButton("×")
        for button in (play, stop, remove):
            button.setFixedWidth(28)
        play.clicked.connect(track.toggle_play_pause)
        playing_slot = lambda playing, button=play: self._set_play_button(button, playing)
        track.playing_changed.connect(playing_slot)
        self._connections.append((track.playing_changed, playing_slot))
        stop.clicked.connect(track.stop)
        loop.toggled.connect(lambda checked, t=track: self._set_loop(t, checked))
        remove.clicked.connect(lambda _=False, t=track: self._remove_track(t))
        row1.addWidget(play)
        row1.addWidget(stop)
        row1.addWidget(name, 1)
        row1.addWidget(loop)
        row1.addWidget(remove)
        card_layout.addLayout(row1)

        row2 = QHBoxLayout()
        seek = QSlider(Qt.Orientation.Horizontal)
        seek.setRange(0, max(0, track.player.duration()))
        time_label = QLabel("00:00 / 00:00")
        mute = QPushButton("🔇" if track.audio.isMuted() else "🔊")
        mute.setCheckable(True)
        mute.setChecked(track.audio.isMuted())
        volume = QSlider(Qt.Orientation.Horizontal)
        volume.setRange(0, 100)
        volume.setValue(round(track.volume * 100))
        seek.sliderMoved.connect(track.set_position)
        mute.toggled.connect(lambda checked, t=track, button=mute: self._set_muted(t, button, checked))
        volume.valueChanged.connect(lambda value, t=track, slider=volume: self._volume_changed(t, slider, value))
        volume.sliderReleased.connect(lambda t=track, slider=volume: self._commit_volume(t, slider))
        track.position_changed.connect(seek.setValue)
        track.duration_changed.connect(seek.setMaximum)
        position_time_slot = lambda value, label=time_label, t=track: self._update_time(label, value, t.player.duration())
        duration_time_slot = lambda value, label=time_label, t=track: self._update_time(label, t.player.position(), value)
        track.position_changed.connect(position_time_slot)
        track.duration_changed.connect(duration_time_slot)
        self._connections.extend([
            (track.position_changed, seek.setValue),
            (track.duration_changed, seek.setMaximum),
            (track.position_changed, position_time_slot),
            (track.duration_changed, duration_time_slot),
        ])
        row2.addWidget(seek, 1)
        row2.addWidget(time_label)
        row2.addWidget(mute)
        row2.addWidget(volume, 1)
        card_layout.addLayout(row2)
        self._tracks_layout.insertWidget(self._tracks_layout.count() - 1, card)

    @staticmethod
    def _set_play_button(button, playing: bool) -> None:
        if isValid(button):
            button.setText("⏸" if playing else "▶")

    def _remove_track(self, track) -> None:
        if isValid(self):
            self.manager.remove_track(self.source, track)

    def _set_muted(self, track, button, checked: bool) -> None:
        if isValid(self) and isValid(button):
            track.set_muted(checked)
            button.setText("🔇" if checked else "🔊")

    def _volume_changed(self, track, slider, value: int) -> None:
        if isValid(self) and isValid(slider) and not slider.isSliderDown():
            self._commit_volume(track, slider)

    def _commit_volume(self, track, slider) -> None:
        if isValid(self) and isValid(slider):
            track.set_volume(slider.value() / 100.0)
            self.manager.commit_track_volume(self.source, track)

    def _set_loop(self, track, checked: bool) -> None:
        if isValid(self):
            track.loop = bool(checked)
            self.manager.commit_track_volume(self.source, track)

    @staticmethod
    def _update_time(label, position: int, duration: int) -> None:
        if not isValid(label):
            return
        fmt = lambda ms: f"{max(0, ms)//60000:02d}:{(max(0, ms)//1000)%60:02d}"
        label.setText(f"{fmt(position)} / {fmt(duration)}")

    def _cleanup(self) -> None:
        for signal, slot in self._connections:
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        self._connections.clear()
        try:
            self.manager.tracks_changed.disconnect(self._tracks_changed)
        except (RuntimeError, TypeError):
            pass

    def closeEvent(self, event) -> None:
        self._cleanup()
        super().closeEvent(event)
