from __future__ import annotations

from dataclasses import dataclass


@dataclass
class GeneratedAnswer:
    answer_text: str
    used_chunk_ids: list[str]
