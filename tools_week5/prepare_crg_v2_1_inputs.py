#!/usr/bin/env python3
"""Prepare non-destructive CRG v2.1 inputs from an existing Week 5 E5 run.

The original Stage 4 and runtime evidence remain unchanged.  This tool adds a
structured SDF region annotation to a copied finding file and converts the
recorded IMU graph evidence into the normal Stage 5 runtime_graph contract.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


REGION_ID = "imu.angular_velocity.z.noise.mean"


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return value


def _write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as input_file:
        for chunk in iter(lambda: input_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def prepare_e5_inputs(run_dir: Path, output_dir: Path) -> dict[str, Any]:
    run_dir = run_dir.resolve(strict=True)
    stage4_path = run_dir / "integrity/scan_run/stage4_findings.json"
    imu_graph_path = run_dir / "runtime/imu_graph.json"
    stage4 = _load(stage4_path)
    imu_graph = _load(imu_graph_path)

    annotated = 0
    for finding in stage4.get("findings", []):
        if not isinstance(finding, dict):
            continue
        affected_files = [
            str(item.get("path") if isinstance(item, dict) else item)
            for item in finding.get("affected_files", [])
        ]
        waffle_paths = [
            path for path in affected_files if Path(path).name == "waffle.model"
        ]
        if not waffle_paths:
            continue
        finding["affected_regions"] = [
            {"file": path, "region_id": REGION_ID}
            for path in waffle_paths
        ]
        annotated += 1
    if not annotated:
        raise ValueError("No waffle.model finding was found in the Stage 4 input")

    imu_publishers = imu_graph.get("imu_publishers") or []
    drive_subscribers = imu_graph.get("diff_drive_subscribers") or []
    imu_subscribers = imu_graph.get("imu_subscriber_endpoints") or []
    if not any(item and item[0] == "/imu" for item in imu_publishers):
        raise ValueError("Recorded E5 graph does not show /turtlebot3_imu -> /imu")
    if not any(item and item[0] == "/cmd_vel" for item in drive_subscribers):
        raise ValueError("Recorded E5 graph does not show /cmd_vel -> diff-drive")
    if imu_subscribers:
        raise ValueError("Recorded E5 graph has /imu subscribers; scope is not negative")

    runtime_graph = {
        "source": "week5_recorded_imu_graph",
        "capture": {
            "coverage": "scoped_complete",
            "launch_profile": "tb3_simulation_launch",
            "missing_components": [],
            "scope": {
                "nodes": ["/turtlebot3_imu", "/turtlebot3_diff_drive"],
                "interfaces": ["/imu", "/cmd_vel"],
                "assertions": {
                    "imu_subscriber_count": 0,
                    "diff_drive_subscribes_cmd_vel": True,
                },
            },
        },
        "nodes": [
            {
                "package": "gazebo_plugins",
                "node": "/turtlebot3_imu",
                "publishers": [str(item[0]) for item in imu_publishers if item],
                "subscribers": [],
                "services": [],
                "service_clients": [],
                "action_servers": [],
                "action_clients": [],
            },
            {
                "package": "gazebo_plugins",
                "node": "/turtlebot3_diff_drive",
                "publishers": [],
                "subscribers": [str(item[0]) for item in drive_subscribers if item],
                "services": [],
                "service_clients": [],
                "action_servers": [],
                "action_clients": [],
            },
        ],
        "remappings": [],
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    stage4_output = output_dir / "stage4_findings_region_enriched.json"
    runtime_output = output_dir / "runtime_graph_scoped_complete.json"
    _write(stage4_output, stage4)
    _write(runtime_output, runtime_graph)
    manifest = {
        "schema_version": "crg-v2.1-week5-inputs-1.0",
        "source_stage4": str(stage4_path),
        "source_stage4_sha256": _sha256(stage4_path),
        "source_imu_graph": str(imu_graph_path),
        "source_imu_graph_sha256": _sha256(imu_graph_path),
        "stage4_output": str(stage4_output),
        "stage4_output_sha256": _sha256(stage4_output),
        "runtime_output": str(runtime_output),
        "runtime_output_sha256": _sha256(runtime_output),
        "affected_region": REGION_ID,
        "annotated_findings": annotated,
    }
    _write(output_dir / "manifest.json", manifest)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    manifest = prepare_e5_inputs(args.run_dir, args.output_dir)
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
