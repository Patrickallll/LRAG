from __future__ import annotations

import json
from pathlib import Path

from .models import IndexedChunk, KeywordIndex


def save_keyword_index(index: KeywordIndex, output_path: str | Path) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "created_at": index.created_at,
        "average_chunk_length": index.average_chunk_length,
        "document_count": index.document_count,
        "chunk_count": index.chunk_count,
        "document_frequency": index.document_frequency,
        "chunks": [
            {
                "chunk_id": chunk.chunk_id,
                "doc_id": chunk.doc_id,
                "title": chunk.title,
                "source_path": chunk.source_path,
                "chunk_index": chunk.chunk_index,
                "start_char": chunk.start_char,
                "end_char": chunk.end_char,
                "text": chunk.text,
                "token_counts": chunk.token_counts,
                "token_length": chunk.token_length,
            }
            for chunk in index.chunks
        ],
    }

    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)

    return path


def load_keyword_index(index_path: str | Path) -> KeywordIndex:
    path = Path(index_path)
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)

    chunks = [IndexedChunk(**chunk) for chunk in payload["chunks"]]
    return KeywordIndex(
        created_at=payload["created_at"],
        average_chunk_length=payload["average_chunk_length"],
        document_count=payload["document_count"],
        chunk_count=payload["chunk_count"],
        document_frequency=payload["document_frequency"],
        chunks=chunks,
    )
