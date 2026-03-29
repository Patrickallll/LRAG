from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ProjectConfig:
    name: str = "lrag"
    env: str = "dev"


@dataclass
class PathsConfig:
    raw_data_dir: str = "data/raw"
    keyword_index_dir: str = "indices/keyword_store"
    report_dir: str = "artifacts/reports"
    cache_dir: str = "artifacts/cache"
    index_filename: str = "minimal_index.json"

    def index_path(self, root_dir: Path) -> Path:
        return root_dir / self.keyword_index_dir / self.index_filename


@dataclass
class ProcessingConfig:
    chunk_size_chars: int = 400
    chunk_overlap_chars: int = 80
    min_chunk_size_chars: int = 120


@dataclass
class RetrievalConfig:
    top_k_recall: int = 5
    algorithm: str = "bm25"
    bm25_plus_delta: float = 1.0


@dataclass
class GenerationConfig:
    max_context_chunks: int = 3
    max_answer_sentences: int = 3
    max_excerpt_chars: int = 240
    require_citation: bool = True


@dataclass
class AppConfig:
    project: ProjectConfig = field(default_factory=ProjectConfig)
    paths: PathsConfig = field(default_factory=PathsConfig)
    processing: ProcessingConfig = field(default_factory=ProcessingConfig)
    retrieval: RetrievalConfig = field(default_factory=RetrievalConfig)
    generation: GenerationConfig = field(default_factory=GenerationConfig)
