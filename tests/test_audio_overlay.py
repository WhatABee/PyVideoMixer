import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from core.audio_overlay import AudioOverlayManager
from sources.video_source import VideoSource


class FakeTrack:
    def __init__(self, path, volume=0.0, loop=False, parent=None):
        self.path = str(Path(path).resolve())
        self.volume = float(volume)
        self.loop = bool(loop)
        self.play = Mock()
        self.pause = Mock()
        self.dispose = Mock()

    def set_volume(self, value):
        self.volume = float(value)


class AudioOverlayTests(unittest.TestCase):
    def make_manager(self, directory):
        manager = AudioOverlayManager()
        manager.cache_path = Path(directory) / "audio-cache.json"
        manager._cache = {}
        return manager

    def test_adds_three_tracks_and_persists_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = self.make_manager(directory)
            source = Mock(path=str(Path(directory) / "video.mp4"))
            with patch("core.audio_overlay.AudioTrackPlayer", FakeTrack):
                paths = []
                for index in range(3):
                    path = Path(directory) / f"track{index}.mp3"
                    path.write_bytes(b"audio")
                    paths.append(path)
                    self.assertIsNotNone(manager.add_track(source, str(path)))

            self.assertEqual(len(manager._players[id(source)]), 3)
            saved = json.loads(manager.cache_path.read_text(encoding="utf-8"))
            self.assertEqual(len(saved[str(Path(source.path).resolve())]), 3)

    def test_commit_track_volume_balances_video_and_emits_signal(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = self.make_manager(directory)
            source = VideoSource("video", str(Path(directory) / "video.mp4"))
            track = FakeTrack(Path(directory) / "track.mp3", volume=0.35)
            source.set_volume = Mock()
            signal = Mock()
            manager.volume_balance_changed.connect(signal)
            manager._sources[id(source)] = source
            manager._players[id(source)] = [track]
            manager.commit_track_volume(source, track)
            source.set_volume.assert_called_once_with(0.65)
            signal.assert_called_once_with(source, 0.65)
            source.dispose()

    def test_program_change_only_plays_active_non_frozen_non_black_source(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = self.make_manager(directory)
            active = Mock(path=str(Path(directory) / "active.mp4"), is_playing=True)
            inactive = Mock(path=str(Path(directory) / "inactive.mp4"), is_playing=True)
            active_track = FakeTrack(Path(directory) / "active.mp3")
            inactive_track = FakeTrack(Path(directory) / "inactive.mp3")
            manager._sources = {id(active): active, id(inactive): inactive}
            manager._players = {id(active): [active_track], id(inactive): [inactive_track]}

            manager.on_program_changed(active, False, False)
            active_track.play.assert_called_once_with()
            inactive_track.pause.assert_called_once_with()
            active_track.play.reset_mock()
            active_track.pause.reset_mock()
            manager.on_program_changed(active, True, False)
            active_track.pause.assert_called_once_with()
            manager.on_program_changed(active, False, True)
            active_track.pause.call_count

    def test_detach_and_release_dispose_all_players_and_clear_maps(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = self.make_manager(directory)
            first = Mock(path=str(Path(directory) / "first.mp4"))
            second = Mock(path=str(Path(directory) / "second.mp4"))
            tracks = [FakeTrack(Path(directory) / "one.mp3"), FakeTrack(Path(directory) / "two.mp3")]
            manager._sources = {id(first): first, id(second): second}
            manager._players = {id(first): [tracks[0]], id(second): [tracks[1]]}
            manager.detach_source(first)
            tracks[0].dispose.assert_called_once_with()
            self.assertNotIn(id(first), manager._players)
            manager.release_players()
            tracks[1].dispose.assert_called_once_with()
            self.assertEqual(manager._players, {})
            self.assertEqual(manager._sources, {})
            self.assertEqual(manager._session_tracks, set())


if __name__ == "__main__":
    unittest.main()
