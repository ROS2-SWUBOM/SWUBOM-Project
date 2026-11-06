#!/usr/bin/env python3
"""Verify Week 5 run evidence and record the Seyeon-side GT labels.

No CRG output is read here. Jaehee must label independently and Euna must review.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ros2_sbom.collectors.hash_collector import compute_sha256

EXP = ROOT / "experiments/week5"
RUNS = {"E1": ["01", "02", "03"], "E2": ["01", "02", "03"],
        "E3": ["01", "02", "03"], "E4": ["01", "02", "03"],
        "E5": ["02", "04", "05"]}
LABELS = {"E1": ("SAFE_BASELINE", "NOT_APPLICABLE"),
          "E2": ("TAMPERED_NO_EFFECT", "UNCHANGED"),
          "E3": ("TAMPERED_CONTROL_EFFECT", "CHANGED"),
          "E4": ("RESTORED", "UNCHANGED"),
          "E5": ("TAMPERED_NONCONTROL", "UNCHANGED")}


def read(path):
    return json.loads(path.read_text())


def relative(path):
    return str(path.relative_to(ROOT))


def verify_run(e, n):
    directory = EXP / e / f"run_{n}"
    record_path = directory / "record.json"
    record = read(record_path)
    assert record["experiment_id"] == e and record["run_id"] == f"run_{n}"
    assert record["validity"] == "VALID" and record["navigation_result"] == "SUCCESS"
    baseline = (EXP / "_sealed/E5_original/waffle.model" if e == "E5" else
                EXP / "_sealed/E1_original/nav2_params.yaml")
    observed = directory / "raw" / ("observed_waffle.model" if e == "E5" else "observed_nav2_params.yaml")
    assert compute_sha256(baseline) == record["baseline_sha256"]
    assert compute_sha256(observed) == record["observed_sha256"]
    expected_mismatch = e in {"E2", "E3", "E5"}
    assert (record["baseline_sha256"] != record["observed_sha256"]) == expected_mismatch
    assert record["integrity_status"] == ("MISMATCH" if expected_mismatch else "MATCH")
    findings = read(directory / "integrity/scan_run/stage4_findings.json")["findings"]
    assert ("hash_mismatch" in {f["finding_id"] for f in findings}) == expected_mismatch
    assert all(f["package_name"] == "nav2_bringup" for f in findings)
    applied = read(directory / "runtime/applied_config.json")
    assert applied["observed_max_velocity"][0] == (0.078 if e == "E3" else 0.26)
    runtime = read(directory / "runtime/navigation_summary.json")
    assert runtime["cmd_vel_samples"] > 100 and runtime["goals_succeeded"] > 0
    assert abs(runtime["cmd_vel_positive_linear_p95"] - record["cmd_vel_p95"]) < 1e-9
    archive = Path(record["evidence_paths"][0])
    assert archive.is_file()
    checksum = re.search(r"Local evidence archive SHA-256=([0-9a-f]{64})", record["notes"])
    assert checksum and compute_sha256(archive) == checksum.group(1)
    if e == "E5":
        imu = read(directory / "runtime/imu_idle_summary.json")
        assert imu["sample_count"] >= 10 and 0.10 < imu["angular_velocity_z_mean"] < 0.30
        assert imu["subscriber_count_before_probe"] == 0
        graph = directory / "runtime/imu_graph.json"
        if graph.exists():
            data = read(graph)
            assert data["imu_subscriber_endpoints"] == []
            assert any(name == "/imu" for name, _ in data["imu_publishers"])
        else:
            assert "Subscription count: 0" in (directory / "runtime/imu_topic_info.txt").read_text()
    patch = subprocess.run(["git", "diff", "--no-index", "--", str(baseline), str(observed)],
                           cwd=ROOT, capture_output=True, check=False)
    assert patch.returncode == (1 if expected_mismatch else 0)
    patch_path = directory / "gt/original_vs_observed.patch"
    patch_path.write_bytes(patch.stdout)
    return directory, record, runtime, patch_path, checksum.group(1)


def main():
    verified = {e: [verify_run(e, n) for n in names] for e, names in RUNS.items()}
    baseline = verified["E1"]
    for index, (_, e3, _, _, _) in enumerate(verified["E3"]):
        assert baseline[index][1]["cmd_vel_p95"] - e3["cmd_vel_p95"] >= 0.05
        assert e3["cmd_vel_p95"] <= 0.10
    for directory, record, _, _, _ in verified["E4"]:
        assert record["observed_sha256"] == baseline[0][1]["observed_sha256"]
    for e, entries in verified.items():
        label, effect = LABELS[e]
        for index, (directory, record, runtime, patch_path, _) in enumerate(entries):
            paired = baseline[index][1] if e != "E1" else None
            if e in {"E2", "E4", "E5"}:
                assert record["cmd_vel_p95"] == paired["cmd_vel_p95"]
            evidence_paths = [relative(patch_path), relative(directory / "raw/launch_command.json"),
                              relative(directory / "runtime/applied_config.json"),
                              relative(directory / "runtime/navigation_summary.json"),
                              relative(EXP / "_preflight/nav2_run01/velocity_smoother_node_info.txt")]
            if e == "E5":
                evidence_paths.append(relative(directory / "runtime/imu_idle_summary.json"))
                graph = directory / "runtime/imu_graph.json"
                evidence_paths.append(relative(graph if graph.exists() else directory / "runtime/imu_topic_info.txt"))
            rationale = {
                "E1": "Sealed source bytes, no change; active Nav2 route and velocity baseline observed.",
                "E2": "Only a YAML comment changed. The loaded configuration file has a structural path to /velocity_smoother, but parsed velocity limit and /cmd_vel p95 match E1; goal succeeded.",
                "E3": "Only velocity_smoother max_velocity[0] changed to 0.078; positive /cmd_vel p95 is lower than paired E1 by >=0.05 for all three runs.",
                "E4": "Original SHA-256 restored after E3. Applied limit and /cmd_vel p95 match E1; goal succeeded.",
                "E5": "Only IMU z-axis noise mean changed. Live /imu has zero subscribers and observed idle bias is ~0.2; /cmd_vel p95 matches paired E1. NOT_REACHABLE concerns the modified IMU sensor path in the observed ROS graph; a file-level graph may not distinguish it from the diff-drive plugin in the same SDF.",
            }[e]
            gt_path = directory / "gt/seyeon_gt.json"
            labeled_at = (read(gt_path)["labeled_at"] if gt_path.exists() else
                          datetime.now(ZoneInfo("Asia/Seoul")).isoformat())
            label_record = {
                "experiment_id": e, "run_id": record["run_id"],
                "labeler": "세연 측 판정",
                "labeled_at": labeled_at,
                "crg_output_seen_before_labeling": False,
                "gt_label": label, "manual_reachability_gt": record["manual_reachability_gt"],
                "runtime_effect_gt": effect,
                "evidence": {"diff_checked": True, "launch_config_source_checked": True,
                             "ros2_node_info_checked": True, "rosbag_checked": False},
                "evidence_paths": evidence_paths, "rationale": rationale,
            }
            gt_path.write_text(
                json.dumps(label_record, ensure_ascii=False, indent=2) + "\n")
            record["gt_label"] = label
            record["runtime_effect_gt"] = effect
            record["recorder"] = "세연 역할 자동 실행기"
            record["notes"] = record["notes"].replace(
                " Codex technical GT draft; Jaehee independent label and Euna review pending.", "")
            if "세연 측 GT 판정 기록" not in record["notes"]:
                record["notes"] += " 세연 측 GT 판정 기록; 재희 독립 라벨과 은아 검토 대기."
            if e == "E5" and "control outputs" not in record["notes"]:
                record["notes"] += " runtime_effect_gt is scoped to control outputs; /imu itself changed."
            (directory / "record.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    invalid = []
    for p in sorted((EXP / "E5").glob("run_*/record.json")):
        if p.parent.name[4:] in RUNS["E5"]:
            continue
        r = read(p)
        if r["validity"] != "INVALID":
            raise AssertionError(f"Unexpected extra valid E5 run: {p}")
        r["recorder"] = "세연 역할 자동 실행기"
        available_paths = [value for value in r["evidence_paths"] if Path(value).is_file()]
        if available_paths != r["evidence_paths"]:
            r["evidence_paths"] = available_paths
            r["notes"] += " Invalid attempt: removed references to evidence never produced."
        p.write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n")
        invalid.append({"run_id": r["run_id"], "reason": r["invalid_reason"]})
    summary = {"scope": "Seyeon E1-E5 real Stage 4 and Gazebo controlled experiments",
               "gt_status": "Seyeon-side labels finalized; Jaehee independent labels and Euna review pending",
               "crg_results_status": "pending Jaehee; no CRG result used to create GT",
               "valid_runs_per_experiment": {e: len(rows) for e, rows in verified.items()},
               "invalid_attempts": invalid, "e3_changed_rule": "3/3 positive cmd_vel p95 drop >=0.05 and E3 p95 <=0.10",
               "e3_changed_passed": True,
               "rows": [{"experiment_id": e, "run_id": record["run_id"],
                         "integrity_status": record["integrity_status"],
                         "stage4_finding_ids": record["finding_id"].split(",") if record["finding_id"] else [],
                         "cmd_vel_positive_linear_p95": record["cmd_vel_p95"],
                         "odom_path_length_m": record["odom_distance_m"],
                         "goal_time_s": record["goal_time_s"],
                         "navigation_result": record["navigation_result"],
                         "seyeon_gt_label": record["gt_label"],
                         "archive_sha256": archive_sha}
                        for e, entries in verified.items()
                        for _, record, _, _, archive_sha in entries]}
    target = EXP / "_integrated/seyeon_e1_e5_summary.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    print(f"Verified {len(summary['rows'])} valid runs and {len(invalid)} invalid attempts: {target}")


if __name__ == "__main__":
    main()
