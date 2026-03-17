from __future__ import annotations

from lrag.generation.models import GeneratedAnswer
from lrag.retrieval.models import RetrievalResult


def format_answer_with_citations(answer: GeneratedAnswer, retrieved_chunks: list[RetrievalResult]) -> str:
    if not retrieved_chunks:
        return answer.answer_text

    numbering: dict[str, int] = {}
    source_lines: list[str] = []

    for index, result in enumerate(retrieved_chunks, start=1):
        numbering[result.chunk.chunk_id] = index
        source_lines.append(
            f"[{index}] {result.chunk.title} | {result.chunk.source_path} | chunk={result.chunk.chunk_index} | score={result.score:.3f}"
        )

    citation_marks = "".join(
        f"[{numbering[chunk_id]}]" for chunk_id in answer.used_chunk_ids if chunk_id in numbering
    )
    header = f"{answer.answer_text} {citation_marks}".strip()
    return header + "\n\n参考片段：\n" + "\n".join(source_lines)
