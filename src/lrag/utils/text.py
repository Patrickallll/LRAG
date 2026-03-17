from __future__ import annotations

import re
from collections import Counter


WHITESPACE_RE = re.compile(r"\s+")
LATIN_TOKEN_RE = re.compile(r"[a-z0-9]+")
CHINESE_SEGMENT_RE = re.compile(r"[\u4e00-\u9fff]+")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？!?；;.\n])")


def normalize_text(text: str) -> str:
    return WHITESPACE_RE.sub(" ", text).strip()


def tokenize(text: str) -> list[str]:
    normalized = normalize_text(text.lower())
    tokens = LATIN_TOKEN_RE.findall(normalized)

    for segment in CHINESE_SEGMENT_RE.findall(normalized):
        if len(segment) == 1:
            tokens.append(segment)
            continue

        tokens.extend(segment)
        tokens.extend(segment[index : index + 2] for index in range(len(segment) - 1))

    return tokens


def token_counts(text: str) -> Counter[str]:
    return Counter(tokenize(text))


def split_sentences(text: str) -> list[str]:
    parts = [item.strip() for item in SENTENCE_SPLIT_RE.split(text) if item.strip()]
    return parts or [normalize_text(text)]


def shorten(text: str, max_chars: int) -> str:
    normalized = normalize_text(text)
    if len(normalized) <= max_chars:
        return normalized
    return normalized[: max_chars - 3].rstrip() + "..."
