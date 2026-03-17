from __future__ import annotations

from pathlib import Path

from lrag.config.models import AppConfig
from lrag.ingestion.loaders import load_documents
from lrag.indexing.builder import build_keyword_index
from lrag.indexing.store import save_keyword_index
from lrag.processing.chunking import chunk_documents


def build_minimal_index(config: AppConfig, project_root: Path) -> Path:
    input_dir = project_root / config.paths.raw_data_dir
    documents = load_documents(input_dir)
    if not documents:
        raise ValueError(f"No supported documents found under: {input_dir}")

    chunks = chunk_documents(
        documents=documents,
        chunk_size_chars=config.processing.chunk_size_chars,
        chunk_overlap_chars=config.processing.chunk_overlap_chars,
        min_chunk_size_chars=config.processing.min_chunk_size_chars,
    )
    if not chunks:
        raise ValueError("Documents were loaded, but no chunks were generated.")

    index = build_keyword_index(chunks)
    output_path = config.paths.index_path(project_root)
    return save_keyword_index(index, output_path)
