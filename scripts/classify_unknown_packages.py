#!/usr/bin/env python3
"""Batch-classify unknown package summaries with Qwen.

The output is checkpointed after every package, so interrupted Colab runs can be
resumed by running the same command again.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ros2_sbom.llm.qwen_client import QwenClient
from ros2_sbom.llm.transformers_qwen_client import TransformersQwenClient


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=ROOT / "output" / "unknown_packages.json",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "output" / "llm_classification_result.json",
    )
    parser.add_argument(
        "--backend",
        choices=("api", "ollama", "transformers"),
        default=os.getenv("QWEN_BACKEND", "api"),
    )
    parser.add_argument("--model", default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--restart",
        action="store_true",
        help="Ignore an existing output checkpoint and classify from the start.",
    )
    return parser


def make_client(backend: str, model: str | None) -> Any:
    if backend == "transformers":
        return TransformersQwenClient(model=model)
    if backend == "ollama":
        os.environ["USE_OLLAMA"] = "true"
    else:
        os.environ["USE_OLLAMA"] = "false"
    return QwenClient(model=model)


def classify_file(
    input_path: Path,
    output_path: Path,
    client: Any,
    limit: int | None = None,
    restart: bool = False,
) -> tuple[int, int]:
    unknowns = _read_list(input_path)
    if limit is not None:
        if limit < 0:
            raise ValueError("--limit must be zero or greater")
        unknowns = unknowns[:limit]

    results = [] if restart else _read_existing(output_path)
    completed = {
        str(item.get("package"))
        for item in results
        if item.get("package") and item.get("reason") != "llm_unavailable"
    }
    failures = 0

    if not client.is_available():
        raise RuntimeError(
            "Selected Qwen backend is unavailable. For api set DASHSCOPE_API_KEY; "
            "for ollama start Ollama; for transformers install torch, transformers, "
            "and accelerate and enable a GPU runtime."
        )

    for index, summary in enumerate(unknowns, start=1):
        package = str(summary.get("package") or summary.get("name") or "").strip()
        if not package:
            print(f"[SKIP] item {index}: package/name is missing")
            continue
        if package in completed:
            print(f"[RESUME] {index}/{len(unknowns)} {package}")
            continue

        raw = client.classify_unknown_package(summary)
        if raw is None:
            failures += 1
            raw = {
                "classification": "unknown_unverified_package",
                "confidence": 0.0,
                "reason": "llm_unavailable",
            }

        result = {
            "package": package,
            "classification": raw.get(
                "classification", "unknown_unverified_package"
            ),
            "confidence": _clamp(raw.get("confidence", 0.0)),
            "reason": str(raw.get("reason", "")),
            "classification_method": getattr(
                client, "classification_method", f"qwen_{client.__class__.__name__}"
            ),
            "model": getattr(client, "model", None),
        }
        results = [item for item in results if item.get("package") != package]
        results.append(result)
        _write_json(output_path, results)
        print(f"[OK] {index}/{len(unknowns)} {package}: {result['classification']}")

    return len(results), failures


def _read_list(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise ValueError(f"{path} must contain a JSON list of objects")
    return data


def _read_existing(path: Path) -> list[dict[str, Any]]:
    return _read_list(path) if path.exists() else []


def _write_json(path: Path, data: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


def _clamp(value: Any) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


def main() -> None:
    args = build_parser().parse_args()
    client = make_client(args.backend, args.model)
    count, failures = classify_file(
        args.input, args.output, client, args.limit, args.restart
    )
    print(f"[DONE] results={count} failures={failures} output={args.output}")
    if failures:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
