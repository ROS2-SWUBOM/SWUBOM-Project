#!/usr/bin/env python3
"""Compare an actual configuration file with a pinned baseline, then run Stage 4.

This is a scoped file scan, not a full package audit. Package ownership and
configuration consumers must be established separately from launch evidence.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ros2_sbom.collectors.hash_collector import collect_file_hashes, compute_sha256
from ros2_sbom.models.runtime_surface import RuntimeSurface
from ros2_sbom.resolver.security_enricher import SecurityStatusEnricher
from scripts.run_stage4 import run_stage4


def scan(target: Path, baseline: Path, baseline_sha256: str, package: str,
         version: str, out: Path,
         affected_regions: list[dict] | None = None) -> dict:
    target, baseline = target.resolve(strict=True), baseline.resolve(strict=True)
    if compute_sha256(baseline) != baseline_sha256:
        raise ValueError("Baseline differs from its pre-recorded SHA-256; refusing scan")
    if target == baseline:
        raise ValueError("Scan a working copy; the sealed baseline is not the target")
    surface = RuntimeSurface(configuration_files=[str(target)])
    entries = collect_file_hashes(
        target.parent, surface, {str(target): baseline_sha256}, str(baseline))
    if len(entries) != 1:
        raise ValueError("Target file was not collected; cannot claim a clean scan")
    obj = SimpleNamespace(name=package, ecosystem="ros", runtime_surface=surface,
                          file_hashes=entries, baseline=None)
    status = SecurityStatusEnricher().enrich_security_status(obj)
    provenance = {
        "finding_origin": "REAL", "scope": "explicit_configuration_file_only",
        "recorded_at": datetime.now(ZoneInfo("Asia/Seoul")).isoformat(),
        "project_commit": subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
        "working_tree_dirty": bool(subprocess.check_output(
            ["git", "-C", str(ROOT), "status", "--porcelain"])),
        "target_file": str(target), "baseline_file": str(baseline),
        "baseline_sha256": baseline_sha256, "observed_sha256": entries[0].hash,
        "package_attribution": "caller-supplied; corroborate with recorded dpkg/launch evidence",
        "scanner_sha256": compute_sha256(Path(__file__)),
    }
    normalized_regions = []
    for item in affected_regions or []:
        if not isinstance(item, dict) or not item.get("region_id"):
            raise ValueError("affected_regions entries require region_id")
        normalized = dict(item)
        normalized.setdefault("file", str(target))
        if str(normalized["file"]) != str(target):
            raise ValueError("affected region must refer to the scanned target")
        normalized_regions.append(normalized)

    data = {"input_provenance": provenance, "packages": [{
        "name": package, "version": version, "ecosystem": "ros",
        "runtime_surface": surface.to_dict(), "file_hashes": [asdict(e) for e in entries],
        "security_status": status.to_dict(),
        "affected_regions": normalized_regions,
    }]}
    out.mkdir(parents=True, exist_ok=False)
    stage2 = out / "stage2_metadata.json"
    stage2.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    collection = run_stage4(stage2, out / "stage4_findings.json")
    mismatch = status.integrity_status == "mismatched"
    if mismatch != any(f.finding_id == "hash_mismatch" for f in collection.findings):
        raise RuntimeError("Stage 4 output does not reflect the measured hash comparison")
    summary = {**provenance, "integrity_status": "MISMATCH" if mismatch else "MATCH",
               "finding_ids": [f.finding_id for f in collection.findings],
               "stage2_sha256": compute_sha256(stage2),
               "stage4_sha256": compute_sha256(out / "stage4_findings.json")}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--baseline-sha256", required=True)
    parser.add_argument("--package", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--affected-region",
        action="append",
        default=[],
        help="Structured region id inside the scanned artifact; repeatable.",
    )
    args = parser.parse_args()
    regions = [
        {"file": str(args.target.resolve()), "region_id": region_id}
        for region_id in args.affected_region
    ]
    print(json.dumps(scan(args.target, args.baseline, args.baseline_sha256,
                          args.package, args.version, args.out, regions), indent=2))


if __name__ == "__main__":
    main()
