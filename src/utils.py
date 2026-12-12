"""Shared configuration, path resolution, logging, and file I/O utilities."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

import pandas as pd
import yaml
from dotenv import load_dotenv


def get_project_root() -> Path:
    """Return the repository root directory relative to this module."""
    return Path(__file__).resolve().parent.parent


def load_env(root: Path | None = None, override: bool = True) -> None:
    """Load environment variables from .env if present (overriding stale shell vars by default)."""
    base = root or get_project_root()
    env_path = base / ".env"
    if env_path.exists():
        load_dotenv(env_path, override=override)


def resolve_path(relative_path: str | Path, root: Path | None = None) -> Path:
    """Resolve a project-relative path against the repository root."""
    base = root or get_project_root()
    path = Path(relative_path)
    return path if path.is_absolute() else base / path


def load_yaml(path: Path) -> dict[str, Any]:
    """Load and parse a YAML file into a dictionary."""
    if not path.exists():
        raise FileNotFoundError(f"YAML file not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Expected mapping at root of YAML file: {path}")
    return data


def load_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load central pipeline configuration from config/config.yaml."""
    path = (
        resolve_path(config_path)
        if config_path is not None
        else get_project_root() / "config" / "config.yaml"
    )
    return load_yaml(path)


def load_column_mapping(mapping_path: str | Path | None = None) -> dict[str, Any]:
    """Load column mapping specification from config/column_mapping.yaml."""
    path = (
        resolve_path(mapping_path)
        if mapping_path is not None
        else get_project_root() / "config" / "column_mapping.yaml"
    )
    return load_yaml(path)


def setup_logger(name: str, level: str | None = None) -> logging.Logger:
    """Create or retrieve a formatted console logger."""
    log_level = (level or os.getenv("LOG_LEVEL", "INFO")).upper()
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(getattr(logging, log_level, logging.INFO))
    return logger


def find_raw_file(config: dict[str, Any], root: Path | None = None) -> Path:
    """Locate the configured raw CSV file or discover a single CSV in data/raw/."""
    raw_file_cfg = config.get("paths", {}).get("raw_file", "").strip()
    if raw_file_cfg:
        candidate = resolve_path(raw_file_cfg, root=root)
        if candidate.exists():
            return candidate
        raise FileNotFoundError(
            f"Configured raw_file does not exist: {candidate}. "
            "Place the Kaggle CSV in data/raw/ and update config/config.yaml."
        )

    raw_dir = resolve_path(config.get("paths", {}).get("raw_dir", "data/raw"), root=root)
    csv_files = sorted(raw_dir.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(
            f"No CSV files found in {raw_dir}. Download the Kaggle dataset into data/raw/."
        )
    if len(csv_files) > 1:
        names = ", ".join(p.name for p in csv_files)
        raise ValueError(
            f"Multiple CSV files found in {raw_dir} ({names}). "
            "Specify paths.raw_file explicitly in config/config.yaml."
        )
    return csv_files[0]


def read_raw_csv(
    raw_path: Path,
    encoding: str | None = None,
    fallback_encodings: list[str] | None = None,
) -> tuple[pd.DataFrame, str]:
    """Read a CSV file trying the preferred encoding and fallbacks cleanly."""
    candidates: list[str] = []
    if encoding:
        candidates.append(encoding)
    for enc in fallback_encodings or ["utf-8", "ISO-8859-1", "cp1252"]:
        if enc not in candidates:
            candidates.append(enc)

    last_error: UnicodeDecodeError | None = None
    for enc in candidates:
        try:
            df = pd.read_csv(raw_path, encoding=enc, low_memory=False)
            return df, enc
        except UnicodeDecodeError as exc:
            last_error = exc
            continue

    raise UnicodeDecodeError(
        last_error.encoding if last_error else "unknown",
        last_error.object if last_error else b"",
        last_error.start if last_error else 0,
        last_error.end if last_error else 0,
        f"Unable to decode {raw_path} using encodings: {candidates}",
    )


def write_json(data: dict[str, Any], output_path: Path) -> Path:
    """Serialize a dictionary to formatted JSON, creating parent directories."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, default=str)
        handle.write("\n")
    return output_path
