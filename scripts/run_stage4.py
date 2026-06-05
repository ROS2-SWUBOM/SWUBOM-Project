#!/usr/bin/env python3
"""
scripts/run_stage4.py

Stage 4 - CVE / non-CVE supply chain finding generation.

Input:
    output/stage2_metadata.json

Output:
    output/stage4_findings.json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ros2_sbom.analyzer.behavior_findings import BehaviorFindingGenerator
from ros2_sbom.analyzer.context_rule_engine import ContextRuleEngine
from ros2_sbom.analyzer.integrity_findings import IntegrityFindingGenerator
from ros2_sbom.analyzer.static_evidence_extractor import StaticEvidenceExtractor
from ros2_sbom.models.finding import FindingCollection, FindingReport

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

DEFAULT_STAGE2 = ROOT / "output" / "stage2_metadata.json"
DEFAULT_OUTPUT = ROOT / "output" / "stage4_findings.json"


def run_stage4(stage2_path: Path, output_path: Path) -> FindingCollection:
    if not stage2_path.exists():
        raise FileNotFoundError(
            f"Stage 2 metadata not found: {stage2_path}\n"
            "Run these first:\n"
            "  python scripts/run_stage1.py\n"
            "  python scripts/fix_stage2_plugin_contamination.py"
        )

    stage2_data = _read_json(stage2_path)
    packages = stage2_data.get("packages", [])

    if not isinstance(packages, list):
        raise ValueError("stage2_metadata.json must contain a packages list.")

    logger.info("=== Stage 4 finding generation started ===")
    logger.info("Target packages: %d", len(packages))

    evidence_extractor = StaticEvidenceExtractor()
    context_rule_engine = ContextRuleEngine()
    integrity_generator = IntegrityFindingGenerator()
    behavior_generator = BehaviorFindingGenerator()

    collection = FindingCollection(
        generated_at=datetime.now(timezone.utc).isoformat()
    )

    for pkg in packages:
        if not isinstance(pkg, dict):
            continue

        pkg_name = pkg.get("name", "unknown")

        try:
            findings = _process_package(
                pkg=pkg,
                evidence_extractor=evidence_extractor,
                context_rule_engine=context_rule_engine,
                integrity_generator=integrity_generator,
                behavior_generator=behavior_generator,
            )
        except Exception as exc:
            logger.warning("Package processing failed (%s): %s", pkg_name, exc)
            continue

        for finding in findings:
            collection.add(finding)

        if findings:
            logger.info(
                "[%s] %d finding(s): %s",
                pkg_name,
                len(findings),
                ", ".join(finding.finding_id for finding in findings),
            )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(collection.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    logger.info("=== Stage 4 completed ===")
    logger.info("Total findings: %d", collection.total_findings)
    logger.info("Output: %s", output_path)

    return collection


def _process_package(
    pkg: dict[str, Any],
    evidence_extractor: StaticEvidenceExtractor,
    context_rule_engine: ContextRuleEngine,
    integrity_generator: IntegrityFindingGenerator,
    behavior_generator: BehaviorFindingGenerator,
) -> list[FindingReport]:
    evidence = evidence_extractor.extract(pkg) or []

    findings: list[FindingReport] = []
    findings.extend(context_rule_engine.evaluate(pkg, evidence) or [])
    findings.extend(integrity_generator.generate(pkg) or [])
    findings.extend(behavior_generator.generate(pkg, evidence) or [])

    return _dedupe_findings(findings)


def _dedupe_findings(findings: list[FindingReport]) -> list[FindingReport]:
    seen: set[tuple[str, str]] = set()
    deduped: list[FindingReport] = []

    for finding in findings:
        key = (finding.package_name, finding.finding_id)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(finding)

    return deduped


def _read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict):
        raise ValueError("JSON root must be an object.")

    return data


def print_summary(collection: FindingCollection) -> None:
    if collection.total_findings == 0:
        print("\nNo findings generated.")
        return

    print(f"\n=== Stage 4 Finding Summary ({collection.total_findings}) ===")

    severity_counts: dict[str, int] = {}
    for finding in collection.findings:
        severity_counts[finding.severity] = severity_counts.get(finding.severity, 0) + 1

    print("\n--- By severity ---")
    for severity in ("critical", "high", "medium", "low", "info"):
        count = severity_counts.get(severity, 0)
        if count:
            print(f"  [{severity.upper():8}] {count}")

    finding_id_counts: dict[str, int] = {}
    for finding in collection.findings:
        finding_id_counts[finding.finding_id] = (
            finding_id_counts.get(finding.finding_id, 0) + 1
        )

    print("\n--- By finding_id ---")
    for finding_id, count in sorted(finding_id_counts.items()):
        print(f"  {finding_id}: {count}")

    package_findings: dict[str, list[FindingReport]] = {}
    for finding in collection.findings:
        package_findings.setdefault(finding.package_name, []).append(finding)

    print("\n--- By package ---")
    for package_name, findings in sorted(package_findings.items()):
        print(f"  [{package_name}]")
        for finding in findings:
            print(f"    {finding.summary()}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Stage 4: Generate supply chain findings."
    )
    parser.add_argument(
        "--stage2",
        type=Path,
        default=DEFAULT_STAGE2,
        help="Stage 2 metadata path.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Stage 4 findings output path.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    result = run_stage4(args.stage2, args.out)
    print_summary(result)