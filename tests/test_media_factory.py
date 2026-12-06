import unittest
from pathlib import Path

from sources.factory import MediaSourceFactory
from sources.image_source import ImageSource
from sources.pdf_source import PdfSource
from sources.pptx_source import PptxSource
from sources.video_source import VideoSource


class MediaSourceFactoryTests(unittest.TestCase):
    def test_supported_extensions_create_expected_sources_without_starting(self):
        cases = (
            ("poster.png", ImageSource),
            ("clip.mp4", VideoSource),
            ("deck.pdf", PdfSource),
            ("slides.pptx", PptxSource),
        )
        sources = []
        try:
            for filename, expected_type in cases:
                source = MediaSourceFactory.create(str(Path("media") / filename))
                sources.append(source)
                self.assertIs(type(source), expected_type)
                self.assertFalse(source.active)
        finally:
            for source in sources:
                source.dispose()

    def test_unsupported_extensions_raise_value_error(self):
        for filename in ("program.exe", "program.unknown", "program"):
            with self.subTest(filename=filename):
                with self.assertRaises(ValueError):
                    MediaSourceFactory.create(filename)


if __name__ == "__main__":
    unittest.main()
