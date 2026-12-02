from pathlib import Path

from sources.base import BaseSource
from sources.image_source import ImageSource
from sources.pdf_source import PdfSource
from sources.pptx_source import PptxSource
from sources.video_source import VideoSource


class MediaSourceFactory:
    VIDEO_EXTENSIONS = {".mp4", ".mkv", ".mov", ".avi", ".m4v", ".webm"}
    IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
    PRESENTATION_EXTENSIONS = {".pptx", ".ppt"}
    FILE_FILTER = (
        "Все поддерживаемые (*.png *.jpg *.jpeg *.webp *.bmp *.pdf *.pptx *.ppt "
        "*.mp4 *.mkv *.mov *.avi *.m4v *.webm *.docx *.txt);;"
        "Презентации (*.pdf *.pptx *.ppt);;"
        "Сценарии (*.docx *.txt *.pdf);;"
        "Все файлы (*)"
    )

    @staticmethod
    def create(path: str) -> BaseSource:
        extension = Path(path).suffix.lower()
        name = Path(path).name
        if extension == ".pdf":
            return PdfSource(name, path)
        if extension in MediaSourceFactory.PRESENTATION_EXTENSIONS:
            return PptxSource(name, path)
        if extension in MediaSourceFactory.VIDEO_EXTENSIONS:
            return VideoSource(name, path, loop=True)
        if extension in MediaSourceFactory.IMAGE_EXTENSIONS:
            return ImageSource(name, path)
        raise ValueError(f"Неподдерживаемый формат: {extension or 'без расширения'}")


VIDEO_EXTENSIONS = MediaSourceFactory.VIDEO_EXTENSIONS
IMAGE_EXTENSIONS = MediaSourceFactory.IMAGE_EXTENSIONS
PRESENTATION_EXTENSIONS = MediaSourceFactory.PRESENTATION_EXTENSIONS
FILE_FILTER = MediaSourceFactory.FILE_FILTER
