#!/usr/bin/env python3
"""Run Stage 4.5 SCTS aggregation."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ros2_sbom.analyzer.scts import SCTSAggregator


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 4.5 SCTS aggregation.")
    parser.add_argument(
        "--stage2",
        type=Path,
        default=ROOT / "output" / "stage2_metadata.json",
        help="Stage 2 metadata JSON path.",
    )
    parser.add_argument(
        "--impact",
        type=Path,
        default=None,
        help="Optional Stage 5 impact JSON path.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "output" / "scts_report.json",
        help="SCTS report output path.",
    )
    args = parser.parse_args(argv)

    if not args.stage2.exists():
        raise FileNotFoundError(f"Stage 2 metadata not found: {args.stage2}")

    stage2 = _read_json(args.stage2)
    impact_map = _read_optional_impact(args.impact)

    aggregator = SCTSAggregator()
    reports = aggregator.aggregate_all(stage2, impact_map)

    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_packages": len(reports),
        "weight_basis": SCTSAggregator.WEIGHTS,
        "reports": [report.to_dict() for report in reports],
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Generated SCTS report for {len(reports)} packages: {args.output}")
    for report in sorted(reports, key=lambda item: item.weighted_total)[:5]:
        print(f"  {report.package_name}: {report.weighted_total:.4f}")
    return 0


def _read_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return data


def _read_optional_impact(path: Path | None) -> dict[str, Any] | None:
    if path is None:
        return None
    if not path.exists():
        print(f"Warning: impact file not found, continuing without impact exposure: {path}")
        return None
    return _read_json(path)


if __name__ == "__main__":
    raise SystemExit(main())
