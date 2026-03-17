from __future__ import annotations

from dataclasses import dataclass


@dataclass
class IndexedChunk:
    chunk_id: str
    doc_id: str
    title: str
    source_path: str
    chunk_index: int
    start_char: int
    end_char: int
    text: str
    token_counts: dict[str, int]
    token_length: int


@dataclass
class KeywordIndex:
    created_at: str
    average_chunk_length: float
    document_count: int
    chunk_count: int
    document_frequency: dict[str, int]
    chunks: list[IndexedChunk]
