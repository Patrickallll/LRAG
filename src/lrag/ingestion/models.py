from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SourceDocument:
    doc_id: str
    title: str
    path: str
    text: str
