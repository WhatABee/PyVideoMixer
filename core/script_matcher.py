"""Match scenario lines to media files."""

from __future__ import annotations

import difflib
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree


SUPPORTED_EXTENSIONS = {
    ".mp4", ".mkv", ".mov", ".avi", ".m4v", ".webm",
    ".png", ".jpg", ".jpeg", ".webp", ".bmp",
    ".pdf", ".ppt", ".pptx",
    ".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac",
}
STOP_WORDS = {"танец", "песня", "ролик", "стихотворение", "видео", "футаж", "фон"}
WORD_NAMESPACE = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _footages_dir() -> Path:
    root = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
    if root.is_dir():
        for child in root.iterdir():
            if child.is_dir() and child.name.casefold() == "footages":
                return child
    destination = root / "footages"
    destination.mkdir(parents=True, exist_ok=True)
    return destination


def _normalize(text: str) -> list[str]:
    text = text.lower().replace("ё", "е")
    words = re.findall(r"[^\W_]+", text, flags=re.UNICODE)
    return [word for word in words if word not in STOP_WORDS]


def _extract_lines(script_path: Path) -> list[str]:
    extension = script_path.suffix.lower()
    if extension == ".docx":
        with zipfile.ZipFile(script_path) as archive:
            document = ElementTree.fromstring(archive.read("word/document.xml"))
        lines = [
            "".join(node.text or "" for node in paragraph.iter(f"{WORD_NAMESPACE}t"))
            for paragraph in document.iter(f"{WORD_NAMESPACE}p")
        ]
    elif extension == ".pdf":
        import fitz

        with fitz.open(script_path) as document:
            lines = [line for page in document for line in page.get_text("text").splitlines()]
    elif extension == ".txt":
        content = None
        for encoding in ("utf-8", "cp1251"):
            try:
                content = script_path.read_text(encoding=encoding)
                break
            except UnicodeDecodeError:
                continue
        if content is None:
            content = script_path.read_text(encoding="utf-8", errors="replace")
        lines = content.splitlines()
    else:
        raise ValueError(f"Неподдерживаемый формат сценария: {extension or 'без расширения'}")

    result = []
    for line in lines:
        cleaned = line.strip()
        folded = cleaned.casefold()
        if not cleaned or folded.startswith(("ведущий", "ведущая", "вместе:")):
            continue
        if len(cleaned) > 160 and '«' not in cleaned and '»' not in cleaned and '"' not in cleaned:
            continue
        if _normalize(cleaned):
            result.append(cleaned)
    return result


def _match_score(line_tokens: list[str], file_tokens: list[str]) -> float:
    if not file_tokens or not line_tokens:
        return 0.0
    matched_weight = 0.0
    total_weight = 0.0
    for file_token in file_tokens:
        weight = 1.5 if len(file_token) >= 4 else 1.0
        total_weight += weight
        best_word_ratio = max(
            difflib.SequenceMatcher(None, file_token, line_token).ratio()
            for line_token in line_tokens
        )
        if best_word_ratio >= 0.75:
            matched_weight += weight
    coverage = matched_weight / total_weight if total_weight else 0.0
    seq_score = difflib.SequenceMatcher(None, line_tokens, file_tokens).ratio()
    return max(coverage, seq_score)


def match_script_detailed(
    script_path: str | Path,
    media_dir: str | Path | None = None,
    threshold: float = 0.70,
) -> list[tuple[Path, str, float]]:
    script = Path(script_path)
    requested_dir = Path(media_dir) if media_dir is not None else script.parent
    files = sorted(
        (path for path in requested_dir.iterdir() if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS),
        key=lambda path: path.name.casefold(),
    ) if requested_dir.is_dir() else []
    if media_dir is None and not files:
        folder = _footages_dir()
        files = sorted(
            (path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS),
            key=lambda path: path.name.casefold(),
        )
    if not files:
        return []

    file_tokens = {path: _normalize(path.stem) for path in files}
    used: set[Path] = set()
    matches: list[tuple[Path, str, float]] = []
    for line in _extract_lines(script):
        line_tokens = _normalize(line)
        best_path = None
        best_score = threshold
        for path in files:
            if path in used:
                continue
            score = _match_score(line_tokens, file_tokens[path])
            if score >= best_score:
                best_path, best_score = path, score
        if best_path is not None:
            used.add(best_path)
            matches.append((best_path, line, best_score))
    return matches


def match_script(
    docx_path: str | Path,
    media_dir: str | Path | None = None,
    threshold: float = 0.70,
) -> list[Path]:
    """Return distinct matching media files in scenario order."""
    return [path for path, _line, _score in match_script_detailed(docx_path, media_dir, threshold)]
