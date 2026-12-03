from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QDialog,
)

from core.script_matcher import match_script_detailed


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
