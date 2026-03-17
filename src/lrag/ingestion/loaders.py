from __future__ import annotations

import hashlib
from pathlib import Path

from lrag.utils.text import normalize_text

from .models import SourceDocument


SUPPORTED_EXTENSIONS = {".txt", ".md"}


def _document_id(path: Path) -> str:
    return hashlib.md5(str(path).encode("utf-8")).hexdigest()[:12]


def discover_documents(input_dir: str | Path) -> list[Path]:
    root = Path(input_dir)
    if not root.exists():
        raise FileNotFoundError(f"Input directory does not exist: {root}")

    candidates = [
        path
        for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    ]
    return sorted(candidates)


def load_documents(input_dir: str | Path) -> list[SourceDocument]:
    documents: list[SourceDocument] = []
    for path in discover_documents(input_dir):
        text = path.read_text(encoding="utf-8", errors="ignore")
        normalized = normalize_text(text)
        if not normalized:
            continue

        documents.append(
            SourceDocument(
                doc_id=_document_id(path),
                title=path.stem,
                path=str(path),
                text=normalized,
            )
        )
    return documents
