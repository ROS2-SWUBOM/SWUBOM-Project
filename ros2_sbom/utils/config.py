"""Helpers for loading project configuration files."""

from pathlib import Path

import yaml


def load_pipeline_config(path: str | Path) -> dict:
    with Path(path).open("r", encoding="utf-8") as stream:
        return yaml.safe_load(stream)
