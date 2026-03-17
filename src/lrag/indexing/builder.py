from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone

from lrag.processing.models import TextChunk
from lrag.utils.text import token_counts

from .models import IndexedChunk, KeywordIndex


def build_keyword_index(chunks: list[TextChunk]) -> KeywordIndex:
    indexed_chunks: list[IndexedChunk] = []
    document_frequency: Counter[str] = Counter()
    total_length = 0

    for chunk in chunks:
        counts = token_counts(chunk.text)
        total_length += sum(counts.values())

        indexed_chunk = IndexedChunk(
            chunk_id=chunk.chunk_id,
            doc_id=chunk.doc_id,
            title=chunk.title,
            source_path=chunk.source_path,
            chunk_index=chunk.chunk_index,
            start_char=chunk.start_char,
            end_char=chunk.end_char,
            text=chunk.text,
            token_counts=dict(counts),
            token_length=sum(counts.values()),
        )
        indexed_chunks.append(indexed_chunk)
        document_frequency.update(counts.keys())

    average_chunk_length = total_length / len(indexed_chunks) if indexed_chunks else 0.0

    return KeywordIndex(
        created_at=datetime.now(timezone.utc).isoformat(),
        average_chunk_length=average_chunk_length,
        document_count=len({chunk.doc_id for chunk in indexed_chunks}),
        chunk_count=len(indexed_chunks),
        document_frequency=dict(document_frequency),
        chunks=indexed_chunks,
    )


def index_to_dict(index: KeywordIndex) -> dict:
    payload = asdict(index)
    payload["chunks"] = [asdict(chunk) for chunk in index.chunks]
    return payload
