import threading
import time
import unittest
from unittest.mock import Mock

from PySide6.QtGui import QImage

from core.output_manager import OutputManager
from sources.base import BaseSource
from sources.image_source import ImageSource


class TransitionStressTests(unittest.TestCase):
    @staticmethod
    def image(color):
        image = QImage(32, 18, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(color)
        return image

    @classmethod
    def make_source(cls, name, color):
        source = ImageSource(name, name)
        source._publish(cls.image(color))
        return source

    def test_one_hundred_cuts_and_fades_keep_threads_stable(self):
        baseline = threading.active_count()
        output = OutputManager(fps=120, transition_ms=40)
        first = self.make_source("first.png", 0xFFFF0000)
        second = self.make_source("second.png", 0xFF0000FF)
        finished = Mock()
        output.transition_finished.connect(finished)
        try:
            output.set_program(first)
            output.set_preview(first)
            output._tick()

            for index in range(100):
                incoming = second if index % 2 else first
                output.set_preview(incoming)
                output.cut()
                self.assertIs(output.program_source, incoming)
                output._tick()

            for index in range(100):
                incoming = first if output.program_source is second else second
                output.set_preview(incoming)
                output.fade(40)
                while output.fade_active:
                    time.sleep(0.01)
                    output._tick()
                self.assertIs(output.program_source, incoming)

            self.assertGreaterEqual(finished.call_count, 200)
            self.assertLessEqual(threading.active_count(), baseline)
        finally:
            output.stop()
            first.dispose()
            second.dispose()

    def test_freeze_black_and_cache_release(self):
        output = OutputManager(fps=120, transition_ms=40)
        source = self.make_source("freeze.png", 0xFF00FF00)
        try:
            output.set_program(source)
            output.set_preview(source)
            output._tick()
            output.set_freeze(True)
            self.assertTrue(output.freeze_active)
            frozen = output.freeze_frame
            self.assertIsNotNone(frozen)
            output.set_black(True)
            self.assertTrue(output.black_active)
            output._tick()
            output.set_black(False)
            output.set_black(True, smooth=True, duration_ms=40)
            while output.black_anim_active:
                time.sleep(0.01)
                output._tick()
            self.assertFalse(output.black_anim_active)
            output.release_cached_frames()
            self.assertIsNone(output.last_content)
            self.assertIsNone(output.freeze_frame)
        finally:
            output.stop()
            source.dispose()

    def test_base_source_dispose_stops_and_clears_frame(self):
        source = BaseSource("test")
        source.start()
        source._publish(self.image(0xFFFFFFFF))
        source.dispose()
        self.assertFalse(source.active)
        self.assertIsNone(source.get_latest())


if __name__ == "__main__":
    unittest.main()
