from __future__ import annotations

import hashlib
from pathlib import Path

from lrag.utils.text import normalize_text

from .models import SourceDocument


SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf"}


def _document_id(path: Path) -> str:
    return hashlib.md5(str(path).encode("utf-8")).hexdigest()[:12]


def _read_pdf(path: Path) -> str:
    import fitz  # pymupdf
    doc = fitz.open(str(path))
    pages = [page.get_text() for page in doc]
    text = "\n".join(pages).strip()

    # 如果 pymupdf 无法提取文字（图片型PDF），尝试 OCR
    if not text:
        try:
            import pytesseract
            from PIL import Image
            import io
            ocr_pages = []
            for page in doc:
                pix = page.get_pixmap(dpi=200)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                ocr_pages.append(pytesseract.image_to_string(img, lang="chi_sim+eng"))
            text = "\n".join(ocr_pages).strip()
        except Exception as ocr_err:
            print(f"OCR 失败: {ocr_err}")

    return text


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
        if path.suffix.lower() == ".pdf":
            text = _read_pdf(path)
        else:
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
