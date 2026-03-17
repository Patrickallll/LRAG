from __future__ import annotations

from lrag.ingestion.models import SourceDocument
from lrag.utils.text import normalize_text

from .models import TextChunk


def chunk_document(
    document: SourceDocument,
    chunk_size_chars: int,
    chunk_overlap_chars: int,
    min_chunk_size_chars: int,
) -> list[TextChunk]:
    text = normalize_text(document.text)
    if not text:
        return []

    if chunk_overlap_chars >= chunk_size_chars:
        raise ValueError("chunk_overlap_chars must be smaller than chunk_size_chars.")

    chunks: list[TextChunk] = []
    start = 0
    chunk_index = 0
    text_length = len(text)

    while start < text_length:
        end = min(start + chunk_size_chars, text_length)
        if end < text_length:
            extension_limit = min(end + 80, text_length)
            boundary = max(text.rfind(marker, end, extension_limit) for marker in ("。", "！", "？", ".", ";", "；", " "))
            if boundary > end:
                end = boundary + 1

        chunk_text = text[start:end].strip()
        if chunk_text and (len(chunk_text) >= min_chunk_size_chars or not chunks):
            chunks.append(
                TextChunk(
                    chunk_id=f"{document.doc_id}-{chunk_index}",
                    doc_id=document.doc_id,
                    title=document.title,
                    source_path=document.path,
                    chunk_index=chunk_index,
                    start_char=start,
                    end_char=end,
                    text=chunk_text,
                )
            )
            chunk_index += 1

        if end >= text_length:
            break

        next_start = max(end - chunk_overlap_chars, start + 1)
        start = next_start

    return chunks


def chunk_documents(
    documents: list[SourceDocument],
    chunk_size_chars: int,
    chunk_overlap_chars: int,
    min_chunk_size_chars: int,
) -> list[TextChunk]:
    all_chunks: list[TextChunk] = []
    for document in documents:
        all_chunks.extend(
            chunk_document(
                document=document,
                chunk_size_chars=chunk_size_chars,
                chunk_overlap_chars=chunk_overlap_chars,
                min_chunk_size_chars=min_chunk_size_chars,
            )
        )
    return all_chunks
