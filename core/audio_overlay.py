"""Audio tracks layered over mixer sources."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer


AUDIO_EXTENSIONS = {".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac"}


class AudioTrackPlayer(QObject):
    position_changed = Signal(int)
    duration_changed = Signal(int)
    playing_changed = Signal(bool)
    volume_changed = Signal(float)

    def __init__(self, path: str, volume: float = 0.0, loop: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.path = str(Path(path).resolve())
        self.loop = bool(loop)
        self.volume = max(0.0, min(1.0, float(volume)))
        self._current_volume = 0.0
        self._op_gen = 0
        self._ramp_timer = QTimer(self)
        self._ramp_timer.setInterval(10)
        self._ramp_timer.timeout.connect(self._ramp_tick)
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(0.0)
        self.player.setAudioOutput(self.audio)
        self.player.setLoops(1)
        self.player.setSource(QUrl.fromLocalFile(self.path))
        self.player.positionChanged.connect(self._on_position)
        self.player.durationChanged.connect(self._on_duration)
        self.player.playbackStateChanged.connect(self._on_state)
        self.player.mediaStatusChanged.connect(self._on_status)

    @property
    def is_playing(self) -> bool:
        return self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    def _ramp_to(self, target: float, duration_ms: int = 70) -> None:
        target = max(0.0, min(1.0, float(target)))
        self._ramp_step = (target - self._current_volume) / max(1, duration_ms // 10)
        self._ramp_target = target
        self._ramp_timer.start()

    @Slot()
    def _ramp_tick(self) -> None:
        remaining = self._ramp_target - self._current_volume
        if abs(remaining) <= max(abs(self._ramp_step), 0.001):
            self._current_volume = self._ramp_target
            self._ramp_timer.stop()
        else:
            self._current_volume += self._ramp_step
        self.audio.setVolume(self._current_volume ** 2)

    @Slot("qint64")
    def _on_position(self, pos: int) -> None:
        self.position_changed.emit(int(pos))

    @Slot("qint64")
    def _on_duration(self, dur: int) -> None:
        self.duration_changed.emit(int(dur))

    @Slot(QMediaPlayer.PlaybackState)
    def _on_state(self, state) -> None:
        self.playing_changed.emit(state == QMediaPlayer.PlaybackState.PlayingState)

    @Slot(QMediaPlayer.MediaStatus)
    def _on_status(self, status) -> None:
        if status == QMediaPlayer.MediaStatus.EndOfMedia and self.loop:
            self.player.setPosition(0)
            self.player.play()

    def play(self) -> None:
        self._op_gen += 1
        self.player.play()
        self._ramp_to(0.0 if self.audio.isMuted() else self.volume)

    def pause(self) -> None:
        self._op_gen += 1
        op_gen = self._op_gen
        self._ramp_to(0.0)
        QTimer.singleShot(80, lambda: self._pause_if_current(op_gen))

    def stop(self) -> None:
        self._op_gen += 1
        op_gen = self._op_gen
        self._ramp_to(0.0)
        QTimer.singleShot(80, lambda: self._stop_if_current(op_gen))

    def _pause_if_current(self, op_gen: int) -> None:
        if op_gen == self._op_gen:
            self.player.pause()

    def _stop_if_current(self, op_gen: int) -> None:
        if op_gen == self._op_gen:
            self.player.stop()

    def dispose(self) -> None:
        self._op_gen += 1
        self._ramp_timer.stop()
        self.player.stop()
        self.player.setSource(QUrl())
        self.deleteLater()

    def toggle_play_pause(self) -> None:
        self.pause() if self.is_playing else self.play()

    def set_position(self, position: int) -> None:
        self.player.setPosition(max(0, int(position)))

    def set_volume(self, volume: float) -> None:
        self.volume = max(0.0, min(1.0, float(volume)))
        self.volume_changed.emit(self.volume)
        if self.is_playing:
            self._ramp_to(self.volume)

    def set_muted(self, muted: bool) -> None:
        self.audio.setMuted(bool(muted))
        self._ramp_to(0.0 if muted else self.volume)


class AudioOverlayManager(QObject):
    volume_balance_changed = Signal(object, float)
    tracks_changed = Signal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.cache_path = (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False)
                           else Path(__file__).resolve().parent.parent) / "audio_overlay_cache.json"
        self._cache: dict[str, list[dict[str, Any]]] = self._load_cache()
        self._players: dict[int, list[AudioTrackPlayer]] = {}
        self._sources: dict[int, object] = {}
        self._session_tracks: set[AudioTrackPlayer] = set()

    def _load_cache(self) -> dict[str, list[dict[str, Any]]]:
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_cache(self) -> None:
        self.cache_path.write_text(json.dumps(self._cache, ensure_ascii=False, indent=2), encoding="utf-8")

    def _key(self, source) -> str:
        path = getattr(source, "path", None)
        if not path:
            return f"mem://{id(source)}"
        return str(Path(path).resolve())

    def _update_cache(self, key: str, tracks: list[AudioTrackPlayer]) -> None:
        if key.startswith("mem://"):
            return
        self._cache[key] = [{"path": t.path, "volume": t.volume, "loop": t.loop} for t in tracks]
        self._save_cache()

    def attach_tracks_to_source(self, source) -> list[AudioTrackPlayer]:
        inst_key = id(source)
        cache_key = self._key(source)
        self._sources[inst_key] = source
        if inst_key not in self._players:
            self._players[inst_key] = []
            records = self._cache.get(cache_key, [])
            for record in records:
                path = str(record.get("path", ""))
                if Path(path).suffix.lower() not in AUDIO_EXTENSIONS or not Path(path).exists():
                    continue
                player = AudioTrackPlayer(path, record.get("volume", 0.0), record.get("loop", False), self)
                self._players[inst_key].append(player)
        return self._players[inst_key]

    def add_track(self, source, audio_path: str) -> AudioTrackPlayer | None:
        path = Path(audio_path).resolve()
        if path.suffix.lower() not in AUDIO_EXTENSIONS or not path.exists():
            return None
        tracks = self.attach_tracks_to_source(source)
        if any(track.path == str(path) for track in tracks):
            return next(track for track in tracks if track.path == str(path))
        player = AudioTrackPlayer(str(path), 0.0, False, self)
        tracks.append(player)
        self._session_tracks.add(player)
        self._update_cache(self._key(source), tracks)
        self.tracks_changed.emit(source)
        return player

    def remove_track(self, source, track) -> None:
        tracks = self.attach_tracks_to_source(source)
        if track in tracks:
            track.dispose()
            self._session_tracks.discard(track)
            tracks.remove(track)
            self._update_cache(self._key(source), tracks)
            self.tracks_changed.emit(source)
            self._update_video_volume(source, tracks)

    def clear_session_tracks(self) -> None:
        for inst_key, tracks in list(self._players.items()):
            session_tracks = [track for track in tracks if track in self._session_tracks]
            if not session_tracks:
                continue
            for track in session_tracks:
                track.dispose()
                tracks.remove(track)
                self._session_tracks.discard(track)
            source = self._sources.get(inst_key)
            self._update_cache(self._key(source), tracks) if source is not None else None
            if source is not None:
                self._update_video_volume(source, tracks)
                self.tracks_changed.emit(source)
            if not tracks:
                self._players.pop(inst_key, None)
                self._sources.pop(inst_key, None)
        self.tracks_changed.emit(None)

    def release_players(self) -> None:
        for tracks in self._players.values():
            for track in tracks:
                track.dispose()
        self._players.clear()
        self._sources.clear()
        self._session_tracks.clear()

    def detach_source(self, source) -> None:
        inst_key = id(source)
        for track in self._players.pop(inst_key, []):
            self._session_tracks.discard(track)
            track.dispose()
        self._sources.pop(inst_key, None)

    def clear_all_cache(self) -> None:
        self.release_players()
        self._cache.clear()
        try:
            self.cache_path.unlink(missing_ok=True)
        except OSError:
            pass
        self.tracks_changed.emit(None)

    def _update_video_volume(self, source, tracks: list[AudioTrackPlayer]) -> None:
        if source.__class__.__name__ == "VideoSource":
            max_v2 = max((t.volume for t in tracks), default=0.0)
            video_volume = max(0.0, 1.0 - max_v2)
            source.set_volume(video_volume)
            self.volume_balance_changed.emit(source, video_volume)

    def commit_track_volume(self, source, track) -> None:
        tracks = self.attach_tracks_to_source(source)
        self._update_cache(self._key(source), tracks)
        self._update_video_volume(source, tracks)

    def on_program_changed(self, active_source, is_frozen: bool, is_black: bool) -> None:
        source_playing = getattr(active_source, "is_playing", True)
        for inst_key, tracks in self._players.items():
            src = self._sources.get(inst_key)
            enabled = active_source is not None and src is active_source and not is_frozen and not is_black and bool(source_playing)
            for track in tracks:
                if enabled:
                    track.play()
                else:
                    track.pause()
