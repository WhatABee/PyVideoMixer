from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QTimer, Qt
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QHBoxLayout,
    QSpinBox,
    QVBoxLayout,
)

from core.script_matcher import match_script_detailed
from sources.base import BaseSource
from sources.factory import FILE_FILTER, MediaSourceFactory
from sources.folder_source import FolderSource
from sources.pdf_source import PdfSource
from sources.pptx_source import PptxSource
from sources.screen_source import ScreenSource

SOURCE_PREFIX = {
    "video": "VID",
    "image": "IMG",
    "pdf": "PDF",
    "pptx": "PPT",
    "folder": "DIR",
    "screen": "CAP",
}


class ScriptImportDialog(QDialog):
    def __init__(self, script_path: str | Path, parent=None) -> None:
        super().__init__(parent)
        self.script_path = Path(script_path)
        self.matches: list[tuple[Path, str, float]] = []
        self.setWindowTitle("Импорт сценария")
        self.resize(760, 500)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Сценарий: {self.script_path}"))
        form = QFormLayout()
        folder_layout = QHBoxLayout()
        self.folder_edit = QLineEdit(str(self.script_path.parent))
        browse_button = QPushButton("Папка...")
        browse_button.clicked.connect(self.choose_folder)
        folder_layout.addWidget(self.folder_edit)
        folder_layout.addWidget(browse_button)
        form.addRow("Папка с медиа:", folder_layout)
        self.threshold_spin = QSpinBox()
        self.threshold_spin.setRange(50, 95)
        self.threshold_spin.setValue(70)
        self.threshold_spin.setSuffix("%")
        form.addRow("Порог совпадения:", self.threshold_spin)
        layout.addLayout(form)

        self.results = QListWidget()
        layout.addWidget(self.results)
        buttons = QHBoxLayout()
        self.add_button = QPushButton("Добавить в пул")
        self.add_button.clicked.connect(self.accept)
        cancel_button = QPushButton("Отмена")
        cancel_button.clicked.connect(self.reject)
        buttons.addStretch()
        buttons.addWidget(self.add_button)
        buttons.addWidget(cancel_button)
        layout.addLayout(buttons)
        self.folder_edit.textChanged.connect(self.refresh)
        self.threshold_spin.valueChanged.connect(self.refresh)
        self.refresh()

    def choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Папка с медиа", self.folder_edit.text())
        if folder:
            self.folder_edit.setText(folder)

    def refresh(self) -> None:
        try:
            self.matches = match_script_detailed(
                self.script_path,
                self.folder_edit.text(),
                self.threshold_spin.value() / 100,
            )
        except Exception as exc:
            self.matches = []
            self.results.clear()
            self.results.addItem(f"Ошибка: {exc}")
            self.add_button.setEnabled(False)
            return
        self.results.clear()
        for index, (path, line, score) in enumerate(self.matches, 1):
            item = QListWidgetItem(f"{index}. [{score:.0%}] {path.name} — {line}")
            item.setToolTip(line)
            self.results.addItem(item)
        self.add_button.setEnabled(bool(self.matches))

    def selected_paths(self) -> list[Path]:
        return [path for path, _line, _score in self.matches]


class MediaController(QObject):
    def __init__(self, main_window) -> None:
        super().__init__(main_window)
        self.w = main_window

    def add_files(self) -> int:
        files, _selected = QFileDialog.getOpenFileNames(
            self.w, "Добавить файлы", "", FILE_FILTER,
            options=QFileDialog.Option.DontUseNativeDialog,
        )
        return self.add_file_paths(files)

    def add_file_paths(self, paths: list[str]) -> int:
        added = 0
        for path in paths:
            extension = Path(path).suffix.lower()
            if extension in {".docx", ".txt"}:
                dialog = ScriptImportDialog(path, self.w)
                if not dialog.exec():
                    continue
                paths_to_add = dialog.selected_paths()
            else:
                paths_to_add = [Path(path)]
            if extension in {".docx", ".txt"} and not paths_to_add:
                QMessageBox.information(self.w, "Сценарий", f"Медиафайлы не найдены:\n{path}")
                continue
            for media_path in paths_to_add:
                try:
                    source = MediaSourceFactory.create(str(media_path))
                    source.start()
                except Exception as exc:
                    QMessageBox.warning(self.w, "Ошибка добавления", f"Не удалось добавить файл:\n{media_path}\n\n{exc}")
                    continue
                self.register_source(source)
                added += 1
        return added

    def add_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self.w, "Добавить папку с фото", "", options=QFileDialog.Option.DontUseNativeDialog)
        if not path:
            return
        try:
            source = FolderSource(Path(path).name, path)
            source.start()
        except Exception as exc:
            QMessageBox.warning(self.w, "Ошибка добавления", f"Не удалось добавить папку:\n{path}\n\n{exc}")
            return
        self.register_source(source)

    def add_capture(self) -> None:
        from ui.main_window import CaptureDialog
        dialog = CaptureDialog(self.w)
        if not dialog.exec():
            return
        monitor, hwnd, fps, title = dialog.settings()
        name = f"Захват: {title[:48]}" if hwnd is not None else f"Захват: монитор {monitor + 1}"
        try:
            source = ScreenSource(name=name, monitor_index=monitor, hwnd=hwnd, fps=fps)
            source.start()
        except Exception as exc:
            QMessageBox.warning(self.w, "Ошибка захвата", str(exc))
            return
        self.register_source(source)

    def register_source(self, source: BaseSource) -> None:
        source.error.connect(self.w._on_source_error)
        if isinstance(source, PdfSource):
            source.page_changed.connect(lambda index, count, src=source: self.w._on_pdf_page_changed(src, index, count))
        if isinstance(source, PptxSource):
            source.converted.connect(lambda _path, src=source: self.w.statusBar().showMessage(f"{src.name}: конвертация завершена, доступно управление слайд-шоу PDF", 6000))
        source.changed.connect(lambda src=source: self.update_item_text(src))
        self.w.sources.append(source)
        item = QListWidgetItem()
        item.setData(Qt.ItemDataRole.UserRole, source)
        self.w.media_list.addItem(item)
        self.update_item_text(source)
        self.w.media_list.setCurrentItem(item)

    def remove_selected(self) -> None:
        item = self.w.media_list.currentItem()
        if item is None:
            return
        source = item.data(Qt.ItemDataRole.UserRole)
        if source is self.w.program_source:
            QMessageBox.information(self.w, "Источник в эфире", "Нельзя удалить источник в Program. Сначала переключите эфир (CUT/FADE).")
            return
        row = self.w.media_list.row(item)
        self.w.media_list.takeItem(row)
        if source in self.w.sources:
            self.w.sources.remove(source)
        if source is self.w.home_source:
            self.w.home_source = None
        QTimer.singleShot(20, lambda s=source: self.dispose_source(s))

    def dispose_source(self, source: BaseSource) -> None:
        self.w.audio_manager.detach_source(source)
        try:
            source.stop()
        except Exception as exc:
            self.w.statusBar().showMessage(f"Остановка источника: {exc}", 5000)
        self.w.output.release_cached_frames()
        self.w.video_output_window._last_image = None
        source.deleteLater()

    def on_rows_moved(self, *_args) -> None:
        self.w.sources = [self.w.media_list.item(index).data(Qt.ItemDataRole.UserRole) for index in range(self.w.media_list.count())]
        for source in self.w.sources:
            self.update_item_text(source)

    def update_item_text(self, source: BaseSource) -> None:
        item = self.find_item(source)
        if item is None:
            return
        index = self.w.media_list.row(item)
        shortcut_prefix = f"[{index + 1}] " if index < 9 else ""
        prefix = SOURCE_PREFIX.get(source.kind, "SRC")
        home_prefix = "Дом: " if source is self.w.home_source else ""
        suffix = ""
        if isinstance(source, PptxSource) and not source.page_count:
            suffix = f"  [{source.stage or 'подготовка'} → PDF]"
        elif isinstance(source, PdfSource) and source.page_count:
            suffix = f"  [{source.page_index + 1}/{source.page_count}]"
        item.setText(f"{shortcut_prefix}{home_prefix}[{prefix}] {source.name}{suffix}")
        item.setToolTip(item.text())

    def find_item(self, source: BaseSource) -> Optional[QListWidgetItem]:
        for index in range(self.w.media_list.count()):
            item = self.w.media_list.item(index)
            if item.data(Qt.ItemDataRole.UserRole) is source:
                return item
        return None
