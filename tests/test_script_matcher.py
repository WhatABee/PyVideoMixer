import tempfile
import unittest
import zipfile
from pathlib import Path

from core.script_matcher import match_script, match_script_detailed


class ScriptMatcherTests(unittest.TestCase):
    @staticmethod
    def make_docx(path, paragraphs):
        body = "".join(
            f'<w:p><w:r><w:t>{text}</w:t></w:r></w:p>'
            for text in paragraphs
        )
        document = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f'<w:body>{body}</w:body></w:document>'
        )
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", document)

    def test_filters_speaker_and_matches_mp3_mp4_at_threshold(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            docx = root / "script.docx"
            self.make_docx(docx, [
                "Ведущая. Вступление программы",
                "Вступление программы",
                "Главная сцена программы",
            ])
            (root / "01-Вступление программы.mp3").write_bytes(b"")
            (root / "02-Главная сцена программы.mp4").write_bytes(b"")

            detailed = match_script_detailed(docx, root, threshold=0.70)
            result = match_script(docx, root, threshold=0.70)

            self.assertEqual([item[0].name for item in detailed], [
                "01-Вступление программы.mp3",
                "02-Главная сцена программы.mp4",
            ])
            self.assertTrue(all(item[2] >= 0.70 for item in detailed))
            self.assertEqual(result, [item[0] for item in detailed])

    def test_matches_follow_script_order(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            docx = root / "script.docx"
            self.make_docx(docx, ["Первая тема", "Вторая тема"])
            (root / "99-Вторая тема.mp4").write_bytes(b"")
            (root / "01-Первая тема.mp3").write_bytes(b"")

            detailed = match_script_detailed(docx, root)

            self.assertEqual([item[0].name for item in detailed], [
                "01-Первая тема.mp3",
                "99-Вторая тема.mp4",
            ])


if __name__ == "__main__":
    unittest.main()
