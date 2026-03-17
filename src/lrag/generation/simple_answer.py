from __future__ import annotations

from lrag.retrieval.models import RetrievalResult
from lrag.utils.text import shorten, split_sentences, tokenize

from .models import GeneratedAnswer


def generate_answer(
    question: str,
    retrieved_chunks: list[RetrievalResult],
    max_context_chunks: int,
    max_answer_sentences: int,
    max_excerpt_chars: int,
) -> GeneratedAnswer:
    if not retrieved_chunks:
        return GeneratedAnswer(
            answer_text="未检索到相关内容。请先补充文档，或换一种更具体的问法。",
            used_chunk_ids=[],
        )

    query_tokens = set(tokenize(question))
    selected_sentences: list[tuple[float, str, str]] = []

    for result in retrieved_chunks[:max_context_chunks]:
        for sentence in split_sentences(result.chunk.text):
            sentence_tokens = set(tokenize(sentence))
            overlap = len(query_tokens & sentence_tokens)
            if overlap <= 0:
                continue
            score = overlap * 10 + result.score
            selected_sentences.append((score, sentence, result.chunk.chunk_id))

    selected_sentences.sort(key=lambda item: item[0], reverse=True)

    answer_parts: list[str] = []
    used_chunk_ids: list[str] = []
    seen_sentences: set[str] = set()

    for _, sentence, chunk_id in selected_sentences:
        if sentence in seen_sentences:
            continue
        seen_sentences.add(sentence)
        if chunk_id not in used_chunk_ids:
            used_chunk_ids.append(chunk_id)
        answer_parts.append(sentence)
        if len(answer_parts) >= max_answer_sentences:
            break

    if not answer_parts:
        top_chunk = retrieved_chunks[0].chunk
        used_chunk_ids.append(top_chunk.chunk_id)
        answer_parts.append(shorten(top_chunk.text, max_excerpt_chars))

    answer = "根据当前检索到的资料，" + " ".join(answer_parts)
    return GeneratedAnswer(answer_text=answer, used_chunk_ids=used_chunk_ids)
