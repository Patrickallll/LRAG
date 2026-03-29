from __future__ import annotations

import math

from lrag.indexing.models import KeywordIndex
from lrag.utils.text import tokenize

from .models import RetrievalResult


def _bm25_score(
    query_tokens: list[str],
    token_counts: dict[str, int],
    token_length: int,
    average_chunk_length: float,
    document_frequency: dict[str, int],
    total_chunks: int,
) -> float:
    if not query_tokens or token_length <= 0 or average_chunk_length <= 0:
        return 0.0

    k1 = 1.5
    b = 0.75
    score = 0.0

    for token in query_tokens:
        tf = token_counts.get(token, 0)
        if tf <= 0:
            continue

        df = document_frequency.get(token, 0)
        idf = math.log(1 + (total_chunks - df + 0.5) / (df + 0.5))
        denominator = tf + k1 * (1 - b + b * token_length / average_chunk_length)
        score += idf * (tf * (k1 + 1) / denominator)

    return score


def _bm25_plus_score(
    query_tokens: list[str],
    token_counts: dict[str, int],
    token_length: int,
    average_chunk_length: float,
    document_frequency: dict[str, int],
    total_chunks: int,
    delta: float = 1.0,
) -> float:
    if not query_tokens or token_length <= 0 or average_chunk_length <= 0:
        return 0.0

    k1 = 1.5
    b = 0.75
    score = 0.0

    for token in query_tokens:
        tf = token_counts.get(token, 0)
        if tf <= 0:
            continue

        df = document_frequency.get(token, 0)
        idf = math.log(1 + (total_chunks - df + 0.5) / (df + 0.5))
        denominator = tf + k1 * (1 - b + b * token_length / average_chunk_length)
        score += idf * (tf * (k1 + 1) / denominator + delta)

    return score


def search_keyword_index(
    index: KeywordIndex,
    question: str,
    top_k: int,
    algorithm: str = "bm25",
    bm25_plus_delta: float = 1.0,
) -> list[RetrievalResult]:
    query_tokens = tokenize(question)
    results: list[RetrievalResult] = []

    for chunk in index.chunks:
        if algorithm == "bm25_plus":
            score = _bm25_plus_score(
                query_tokens=query_tokens,
                token_counts=chunk.token_counts,
                token_length=chunk.token_length,
                average_chunk_length=index.average_chunk_length,
                document_frequency=index.document_frequency,
                total_chunks=index.chunk_count,
                delta=bm25_plus_delta,
            )
        else:
            score = _bm25_score(
                query_tokens=query_tokens,
                token_counts=chunk.token_counts,
                token_length=chunk.token_length,
                average_chunk_length=index.average_chunk_length,
                document_frequency=index.document_frequency,
                total_chunks=index.chunk_count,
            )

        if score <= 0:
            continue
        results.append(RetrievalResult(chunk=chunk, score=score))

    results.sort(key=lambda item: item.score, reverse=True)
    return results[:top_k]
