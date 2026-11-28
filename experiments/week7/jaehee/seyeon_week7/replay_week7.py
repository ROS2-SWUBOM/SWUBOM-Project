"""Reproduce week-7 Stage 5 on Se-yeon's delivered inputs and current code."""
from __future__ import annotations

from collections import Counter, deque
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HOME = Path.home()
PROJECT = HOME / "Downloads/SWUBOM-Project-feature-week6-seyeon-final (1)/SWUBOM-Project-feature-week6-seyeon-final"
HANDOFF = next(p for p in (HOME / "Downloads").iterdir() if p.is_dir() and p.name.startswith("handoff_") and (p / "재희/crg_inputs/E7").is_dir())
INPUTS = HANDOFF / "재희/crg_inputs"
OUT = Path(__file__).resolve().parent
CONDITIONS = ("E1", "E7", "E13A", "E13B0", "E13B1", "E14")
RUNS = ("run_01", "run_02", "run_03")
OFFICIAL_PATH = PROJECT / "evidence/nav2_official_apt/2026-10-16_run09/stage2_metadata.json"


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def csv_write(path: Path, rows: list[dict]):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def dependency_path(packages):
    adj = {p["name"]: list((p.get("depends") or {}).get("exec", [])) for p in packages}
    queue = deque([("nav2_bringup", ["nav2_bringup"])])
    seen = {"nav2_bringup"}
    while queue:
        node, path = queue.popleft()
        if node in {"nav2_controller", "nav2_velocity_smoother"}:
            return path
        for nxt in adj.get(node, []):
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, path + [nxt]))
    return None


def independent_gt():
    """Use only diff, applied configuration, topology, launch identity; no Stage 5/GT."""
    rows = []
    for condition in CONDITIONS:
        for run in RUNS:
            case = INPUTS / condition / run
            record = read(case / "record.json")
            applied = read(case / "applied_config.json")
            graph = read(case / "runtime_graph.json")
            patch = (case / "original_vs_observed.patch").read_text(encoding="utf-8")
            names = {n["node"] for n in graph["nodes"]}
            if condition in {"E1", "E13B0"}:
                verdict, consumer, changed_key = "NO_FINDING", "", ""
            elif condition == "E7":
                assert any(line.startswith("-") and line[1:].strip() == "max_vel_x: 0.26" for line in patch.splitlines())
                assert any(line.startswith("+") and line[1:].strip() == "max_vel_x: 0.078" for line in patch.splitlines())
                assert applied["observed_followpath_max_vel_x"] == 0.078
                consumer, changed_key = "/controller_server", "controller_server.FollowPath.max_vel_x"
                assert consumer in names
                verdict = "REACHABLE_IN_OBSERVED_LAUNCH"
            elif condition in {"E13A", "E13B1"}:
                assert any(line.startswith("-") and line[1:].strip().startswith("max_velocity: [0.26") for line in patch.splitlines())
                assert any(line.startswith("+") and line[1:].strip().startswith("max_velocity: [0.078") for line in patch.splitlines())
                consumer, changed_key = "/velocity_smoother", "velocity_smoother.max_velocity[0]"
                if condition == "E13A":
                    assert applied["observed_max_velocity"][0] == 0.078
                else:
                    assert applied["expected_max_velocity"][0] == 0.078
                    assert applied["observed_max_velocity"] is None
                    assert applied["velocity_smoother_launched"] is False
                verdict = "REACHABLE_IN_OBSERVED_LAUNCH" if consumer in names else "NO_ACTIVE_CONSUMER_IN_OBSERVED_LAUNCH"
            else:
                assert any(line.startswith("-") and line[1:].strip() == "smoothing_frequency: 20.0" for line in patch.splitlines())
                assert any(line.startswith("+") and line[1:].strip() == "smoothing_frequency: 10.0" for line in patch.splitlines())
                consumer, changed_key = "/velocity_smoother", "velocity_smoother.smoothing_frequency"
                assert consumer in names
                verdict = "REACHABLE_IN_OBSERVED_LAUNCH"
            rows.append({
                "condition": condition, "run": run, "finding_scope": changed_key,
                "expected_consumer": consumer, "independent_structural_gt": verdict,
                "graph_coverage": graph.get("capture", {}).get("coverage"),
                "evidence": "original_vs_observed.patch + applied_config.json + runtime_graph.json + cmd_vel_endpoints.json where available",
                "runtime_speed_gt_used": "NO", "crg_output_used": "NO",
                "limitation": "Observed launch only; partial graph coverage cannot establish system-wide nonreachability" if verdict.startswith("NO_ACTIVE") else "Observed launch scope only",
                "record_auto_manual_reachability_ignored": record.get("manual_reachability_gt", ""),
            })
    csv_write(OUT / "independent_structural_gt.csv", rows)
    return rows


def main():
    gt_rows = independent_gt()  # Freeze independently before running Stage 5.
    official = read(OFFICIAL_PATH)
    official_by_name = {p["name"]: p for p in official["packages"]}
    comparison = []
    run_summary = []
    for gt in gt_rows:
        condition, run = gt["condition"], gt["run"]
        source_dir = INPUTS / condition / run
        dest = OUT / "results" / condition / run
        dest.mkdir(parents=True, exist_ok=True)
        record = read(source_dir / "record.json")
        changed = condition not in {"E1", "E13B0"}
        raw_stage2_path = PROJECT / f"experiments/week7/seyeon/runs/{condition}/{run}/integrity/scan_run/stage2_metadata.json"
        raw_stage4_path = PROJECT / f"experiments/week7/seyeon/runs/{condition}/{run}/integrity/scan_run/stage4_findings.json"
        assert raw_stage2_path.exists() and raw_stage4_path.exists()
        assert sha(raw_stage4_path) == sha(source_dir / "stage4_findings.json")
        raw_stage2 = read(raw_stage2_path)
        package = deepcopy(raw_stage2["packages"][0])
        assert package["name"] == "nav2_bringup"
        assert package["version"] == official_by_name["nav2_bringup"]["apt_version"]
        assert record["baseline_sha256"] == package["file_hashes"][0]["baseline_sha256"]
        assert package["file_hashes"][0]["hash"] == record["observed_sha256"]
        assert raw_stage2["input_provenance"]["observed_sha256"] == record["observed_sha256"]
        package["depends"] = official_by_name["nav2_bringup"]["depends"]
        packages = []
        for item in official["packages"]:
            if item["name"] == "nav2_bringup":
                packages.append(package)
            else:
                packages.append({"name": item["name"], "version": item.get("apt_version") or item.get("version"), "ecosystem": item.get("ecosystem", "ros"), "depends": item.get("depends", {}), "runtime_surface": {}})
        stage2 = {
            "input_provenance": {
                "design": "original_week7_stage2_enriched_with_frozen_apt_dependency_snapshot",
                "week7_original_stage2_sha256": sha(raw_stage2_path),
                "official_apt_snapshot_sha256": sha(OFFICIAL_PATH),
                "week7_record_sha256": sha(source_dir / "record.json"),
                "week7_original_stage2_available": True,
                "target_file": record["target_file"],
                "observed_sha256": record["observed_sha256"],
            },
            "packages": packages,
        }
        stage2_path = dest / "stage2_with_dependency_context.json"
        write(stage2_path, stage2)
        map_path = dest / "consumer_map.json"
        map_value = {
            "schema_version": "1.0",
            "mappings": [] if not changed else [{
                "basename": "nav2_params.yaml",
                "consumer_package": "nav2_controller" if condition == "E7" else "nav2_velocity_smoother",
                "consumer_node": "/controller_server" if condition == "E7" else "/velocity_smoother",
                "relationship": "configuration_consumed_by_node",
                "confidence": 1.0,
                "evidence": f"{condition}/{run}/original_vs_observed.patch + applied_config.json; key-specific mapping for this run",
            }],
        }
        write(map_path, map_value)
        result_path = dest / "stage5.json"
        graph_path = dest / "graph.json"
        cmd = [sys.executable, str(PROJECT / "scripts/run_stage5.py"),
               "--stage2", str(stage2_path),
               "--findings", str(source_dir / "stage4_findings.json"),
               "--runtime-graph", str(source_dir / "runtime_graph.json"),
               "--artifact-consumer-map", str(map_path),
               "--mode", "hybrid", "--output", str(result_path),
               "--graph-output", str(graph_path)]
        proc = subprocess.run(cmd, cwd=PROJECT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        (dest / "run_log.txt").write_text(proc.stdout + "\nSTDERR\n" + proc.stderr, encoding="utf-8")
        if proc.returncode:
            raise RuntimeError(f"{condition}/{run} Stage5 failed: {proc.stdout}\n{proc.stderr}")
        result = read(result_path)
        findings = [f for values in result.get("packages", {}).values() for f in values]
        run_summary.append({
            "condition": condition, "run": run,
            "n_stage4_findings": read(source_dir / "stage4_findings.json")["total_findings"],
            "n_stage5_findings": len(findings),
            "analysis_mode": result.get("analysis_mode"),
            "stage2_original_sha256": sha(raw_stage2_path),
            "stage2_enriched_sha256": sha(stage2_path),
            "runtime_graph_coverage": read(source_dir / "runtime_graph.json").get("capture", {}).get("coverage"),
            "crg_code_version": "latest supplied snapshot; includes Se-yeon finding-scoped shared-dependency fix",
            "stage5_sha256": sha(result_path), "graph_sha256": sha(graph_path),
        })
        dep_path = dependency_path(packages)
        for f in findings:
            best = f.get("best_path") or {}
            comparison.append({
                "condition": condition, "run": run, "finding_id": f["report_id"],
                "independent_structural_gt": gt["independent_structural_gt"],
                "dependency_baseline": "ASSOCIATED_WITH_CONTROL_PACKAGE" if dep_path else "NO_ASSOCIATION",
                "dependency_path": " -> ".join(dep_path or []),
                "crg_status": f["impact_status"], "crg_impact_score": f.get("impact_score"),
                "crg_target_interface": best.get("target_interface", ""),
                "crg_path": " -> ".join(best.get("nodes", [])),
                "stage2_original_sha256": sha(raw_stage2_path), "stage2_enriched_sha256": sha(stage2_path),
                "graph_coverage": gt["graph_coverage"],
                "baseline_is_causal_reachability_claim": "NO",
            })
    csv_write(OUT / "run_summary.csv", run_summary)
    csv_write(OUT / "crg_vs_dependency_baseline.csv", comparison)
    print("runs", len(run_summary), "findings", len(comparison))
    print("CRG status", dict(Counter(row["crg_status"] for row in comparison)))
    print("by condition", {c: dict(Counter(row["crg_status"] for row in comparison if row["condition"] == c)) for c in CONDITIONS})


if __name__ == "__main__":
    main()
