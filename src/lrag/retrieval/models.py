from __future__ import annotations

from dataclasses import dataclass

from lrag.indexing.models import IndexedChunk


@dataclass
class RetrievalResult:
    chunk: IndexedChunk
    score: float
