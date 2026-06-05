from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 5 static impact analysis.")
    parser.add_argument(
        "--stage2",
        type=Path,
        default=PROJECT_ROOT / "output" / "stage2_metadata.json",
        help="Stage 2 metadata JSON path.",
    )
    parser.add_argument(
        "--findings",
        type=Path,
        default=PROJECT_ROOT / "output" / "stage4_findings.json",
        help="Stage 4 findings JSON path.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "output" / "stage5_impact.json",
        help="Stage 5 impact report output path.",
    )
    args = parser.parse_args(argv)

    from ros2_sbom.impact.static import analyze_static_impact

    stage2_data = _read_json(args.stage2)
    findings_data = _read_json(args.findings)
    findings = _extract_findings(findings_data)
    package_impacts = analyze_static_impact(stage2_data, findings)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "analysis_limitation": "static analysis only",
        "total_findings": len(findings),
        "impacted_packages": len(package_impacts),
        "packages": package_impacts,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Generated Stage 5 impact report for {len(package_impacts)} packages: {args.output}")
    return 0


def _read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as input_file:
        data = json.load(input_file)
    if not isinstance(data, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return data


def _extract_findings(data: dict[str, Any]) -> list[dict[str, Any]]:
    findings = data.get("findings", data.get("results", []))
    if not isinstance(findings, list):
        raise ValueError("Stage 4 findings JSON must contain a list under 'findings'.")
    return [finding for finding in findings if isinstance(finding, dict)]


if __name__ == "__main__":
    raise SystemExit(main())