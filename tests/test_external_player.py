import unittest
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from core.external_player import ExternalPlayer


class ExternalPlayerTests(unittest.TestCase):
    @patch("subprocess.Popen")
    def test_same_file_and_monitor_does_not_restart_live_process(self, popen):
        process = MagicMock()
        process.poll.return_value = None
        popen.return_value = process
        media = Path(tempfile.gettempdir()) / "videomixer-test-clip.mp4"
        media.touch()
        player = ExternalPlayer("mpv", 1)

        player.play(str(media), 1)
        player.play(str(media), 1)

        popen.assert_called_once()
        process.terminate.assert_not_called()

    @patch("subprocess.Popen")
    def test_different_file_replaces_old_process(self, popen):
        with tempfile.TemporaryDirectory() as directory:
            media1 = Path(directory) / "first.mp4"
            media2 = Path(directory) / "second.mp4"
            media1.touch()
            media2.touch()
            old_process = MagicMock()
            old_process.poll.return_value = None
            new_process = MagicMock()
            new_process.poll.return_value = None
            popen.side_effect = [old_process, new_process]
            player = ExternalPlayer("mpv", 1)

            player.play(str(media1), 1)
            player.play(str(media2), 1)

            old_process.terminate.assert_called_once()
            self.assertEqual(popen.call_count, 2)

    @patch("subprocess.Popen")
    def test_different_monitor_replaces_old_process(self, popen):
        with tempfile.TemporaryDirectory() as directory:
            media = Path(directory) / "clip.mp4"
            media.touch()
            old_process = MagicMock()
            old_process.poll.return_value = None
            new_process = MagicMock()
            new_process.poll.return_value = None
            popen.side_effect = [old_process, new_process]
            player = ExternalPlayer("mpv", 1)

            player.play(str(media), 1)
            player.play(str(media), 2)

            old_process.terminate.assert_called_once()
            self.assertEqual(popen.call_count, 2)


if __name__ == "__main__":
    unittest.main()
