from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .models import AppConfig, GenerationConfig, PathsConfig, ProcessingConfig, ProjectConfig, RetrievalConfig


def _merge_dicts(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge_dicts(merged[key], value)
        else:
            merged[key] = value
    return merged


def _build_config(data: dict[str, Any]) -> AppConfig:
    return AppConfig(
        project=ProjectConfig(**data.get("project", {})),
        paths=PathsConfig(**data.get("paths", {})),
        processing=ProcessingConfig(**data.get("processing", {})),
        retrieval=RetrievalConfig(**data.get("retrieval", {})),
        generation=GenerationConfig(**data.get("generation", {})),
    )


def default_config() -> AppConfig:
    return AppConfig()


def load_config(config_path: str | Path | None = None) -> AppConfig:
    base = asdict(default_config())
    if config_path is None:
        return _build_config(base)

    path = Path(config_path)
    if path.suffix.lower() not in {".json"}:
        raise ValueError("Minimal runnable version only supports JSON config files.")

    with path.open("r", encoding="utf-8") as handle:
        override = json.load(handle)

    merged = _merge_dicts(base, override)
    return _build_config(merged)
