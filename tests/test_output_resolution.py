import unittest
from unittest.mock import Mock

from PySide6.QtCore import QSize
from PySide6.QtGui import QImage

from core.output_manager import OutputManager


class OutputResolutionTests(unittest.TestCase):
    def setUp(self):
        self.manager = OutputManager()

    def assert_resolution(self, resolution, expected_size):
        signal = Mock()
        self.manager.output_frame.connect(signal)
        actual = self.manager.set_output_resolution(resolution, QSize(1920, 1080))
        self.assertEqual((actual.width(), actual.height()), expected_size)
        frame = QImage(expected_size[0], expected_size[1], QImage.Format_RGB32)
        self.manager._emit_output(frame)
        emitted = signal.call_args.args[0]
        self.assertEqual((emitted.width(), emitted.height()), expected_size)

    def test_1280x720(self):
        self.assert_resolution("1280x720", (1280, 720))

    def test_1024x768(self):
        self.assert_resolution("1024x768", (1024, 768))

    def test_auto(self):
        self.assert_resolution("auto", (1920, 1080))


if __name__ == "__main__":
    unittest.main()
