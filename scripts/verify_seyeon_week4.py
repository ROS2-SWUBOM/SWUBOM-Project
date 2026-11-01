#!/usr/bin/env python3
"""Verify Seyeon's frozen Week 3 baseline and cited Week 4 presentation evidence.

Reads sealed captures and pinned Git objects; never starts ROS or a simulator.
An optional output is an automated verification record, not a human signature.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.verify_official_nav2 import verify

BASELINE = "acd130ade9760da986d05d186a1a8d849dc54810"
V2 = "14dba00548111fa770c957863cb3e015a453f389"
RECONCILE = "fe731042dae1d9944375d66edf43420aa070361d"
CAPTURE = ROOT / "evidence/nav2_official_apt/2026-10-16_run09"
AUDIT = "evidence/week3_baseline_audit/BASELINE_SHA256SUMS.json"
EXPECTED_V2 = {
    "graph_final_v2.json": "8c7edc76a5d98069a8e9265e616b8d03b40b8c0eac8153eba266ddaf75965878",
    "stage5_final_v2.json": "9a565ad8271c546214db3e2c35e0eb0bcc9e3edbdeaf9e30a534675a95e2fcd3",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", f"{revision}:{path}"], cwd=ROOT)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text())


def verify_demo(directory):
    manifest = read_json(directory / "SHA256SUMS.json")
    sealed_paths = set()
    for entry in manifest["files"]:
        path = directory / entry["path"]
        require(path.resolve().is_relative_to(directory.resolve()), "Demo seal path escapes run directory")
        require(path.is_file() and sha(path.read_bytes()) == entry["sha256"],
                f"Demo hash mismatch: {entry['path']}")
        sealed_paths.add(entry["path"])
    actual = {str(path.relative_to(directory)) for path in directory.rglob("*")
              if path.is_file() and path.name != "SHA256SUMS.json"}
    require(sealed_paths == actual, "Demo seal does not cover exactly the current files")
    summary = read_json(directory / "summary.json")
    require(summary["status"] == "captured" and summary["purpose"] == "presentation_demo_only",
            "Demo capture did not succeed")
    require(len(summary["screenshots"]) == 2, "Two demo screenshots are required")
    screenshots = []
    for shot in summary["screenshots"]:
        require(shot["path"] in sealed_paths, "Screenshot missing from demo seal")
        data = (directory / shot["path"]).read_bytes()
        require(data.startswith(b"\x89PNG\r\n\x1a\n") and
                [int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")] == [1600, 1000],
                "Screenshot is not a 1600x1000 PNG")
        screenshots.append({"path": str((directory / shot["path"]).relative_to(ROOT)), "sha256": sha(data)})
    require(summary["video"]["path"] in sealed_paths, "Video missing from demo seal")
    frames = read_json(directory / "video_frames.json")
    require(len(frames) == summary["video"]["frames"] and len(frames) >= 100, "Video frame log is incomplete")
    odometry = read_json(directory / "odometry_samples.json")
    displacement = max(math.hypot(row["x"] - odometry[0]["x"], row["y"] - odometry[0]["y"]) for row in odometry)
    require(displacement >= 0.2, "Demo does not demonstrate robot motion")
    traffic = read_json(directory / "traffic_samples.json")
    require(any(row["topic"] == "/cmd_vel" and abs(row["linear_x"]) + abs(row["angular_z"]) > 1e-6
                for row in traffic), "Demo has no nonzero /cmd_vel traffic")
    goals = read_json(directory / "goal_events.json")
    require(any(goal.get("status") == 4 for goal in goals), "Demo has no completed navigation goal")
    return {"status": "captured", "purpose": "presentation_demo_only", "screenshots_captured": 2,
            "screenshots": screenshots, "video": summary["video"],
            "directory": str(directory.relative_to(ROOT)), "sealed_files_verified": len(sealed_paths),
            "manifest_sha256": sha((directory / "SHA256SUMS.json").read_bytes()),
            "maximum_simulated_displacement_metres": displacement,
            "accepted_goals": sum(goal.get("accepted", False) for goal in goals),
            "completed_goals": sum(goal.get("status") == 4 for goal in goals),
            "gui_launch_attempted": True, "baseline_quantitative_capture_modified": False}


def run():
    frozen_manifest_bytes = git_bytes(BASELINE, AUDIT)
    frozen_manifest = json.loads(frozen_manifest_bytes)
    require(sha(frozen_manifest_bytes) == "a83cec969d4f7ba689951b2bb1c6962aad93396c6dc9da4b8635caa3d81e097e",
            "Pinned baseline manifest does not match approval record")
    require(len(frozen_manifest["files"]) == 58, "Unexpected baseline manifest size")
    for entry in frozen_manifest["files"]:
        require(sha(git_bytes(BASELINE, entry["path"])) == entry["sha256"],
                f"Pinned baseline mismatch: {entry['path']}")
    frozen_data = [entry for entry in frozen_manifest["files"]
                   if entry["path"].startswith(("evidence/week3/graph_", "evidence/week3/stage5_"))]
    for entry in frozen_data:
        require(sha((ROOT / entry["path"]).read_bytes()) == entry["sha256"],
                f"Working Week 3 data differs from approved snapshot: {entry['path']}")

    # The working manifest describes a later historical review. Report its drift;
    # do not reseal it or silently approve today's Week 4 configuration.
    current_manifest = read_json(ROOT / AUDIT)
    drift = []
    for entry in current_manifest["files"]:
        path = ROOT / entry["path"]
        actual = sha(path.read_bytes()) if path.is_file() else None
        if actual != entry["sha256"]:
            drift.append({"path": entry["path"], "manifest_sha256": entry["sha256"],
                          "working_sha256": actual})
    capture = verify(CAPTURE)
    capture_seal = sha((CAPTURE / "SHA256SUMS.json").read_bytes())
    require(capture_seal == "695023d73322273cd3b6354b55b5abd17737510a431a56ccf8b217484234f715",
            "Official capture manifest changed")
    require(capture["sealed_files_verified"] == 227, "Unexpected capture file count")
    for scenario, count in (("nav2_idle", 0), ("nav2_navigating", 2396)):
        metrics = capture["scenarios"][scenario]
        require(metrics["cmd_vel_messages"] == count, f"Unexpected traffic: {scenario}")
        require((metrics["observed_nodes"], metrics["mapped_nodes"], metrics["unknown_nodes"]) == (26, 21, 5),
                f"Unexpected node counts: {scenario}")
    goals = read_json(CAPTURE / "navigation_goal_events_final.json")
    accepted = sum(event.get("accepted") is True for event in goals)
    succeeded = sum(event.get("status") == 4 for event in goals)
    canceled = [event for event in goals if event.get("cancel_requested_by_capture") and event.get("cancel_accepted")]
    require((accepted, succeeded, len(canceled)) == (7, 6, 1), "Goal events disagree with slide claims")

    v2_files = {}
    v2_objects = {}
    for name, expected in EXPECTED_V2.items():
        data = git_bytes(V2, "evidence/week3/" + name)
        require(sha(data) == expected, f"Unexpected corrected v2 hash: {name}")
        v2_objects[name] = json.loads(data)
        v2_files[name] = {"reviewed_sha256": expected,
                         "working_sha256": sha((ROOT / "evidence/week3" / name).read_bytes())}
    graph = v2_objects["graph_final_v2.json"]
    report = v2_objects["stage5_final_v2.json"]
    require((len(graph["nodes"]), len(graph["edges"])) == (249, 1075), "Unexpected v2 graph size")
    require(not any(edge.get("inference_method") == "keyword" for edge in graph["edges"]), "Keyword edge remains")
    findings = [finding for rows in report["packages"].values() for finding in rows]
    reachable = [finding for finding in findings if finding["impact_status"] == "critical_interface_reachable"]
    paths = [(finding["package_name"], path) for finding in reachable
             for path in [finding.get("best_path"), *finding.get("alternative_paths", [])] if path]
    require(len(reachable) == 6 and len(paths) == 10, "Unexpected finding/path count")
    require(sum(f["package_name"] == "nav2_rviz_plugins" for f in reachable) == 1, "RViz finding count differs")
    require(sum(package == "nav2_rviz_plugins" for package, _ in paths) == 1, "RViz path count differs")
    require(all(f["impact_status"] == "verified_not_reachable" for f in report["packages"]["nav2_bt_navigator"]),
            "bt_navigator model result changed")

    reconciliation = {}
    for scenario in ("nav2_idle", "nav2_navigating"):
        relative = f"evidence/week4_reconcile/nav2_v2_{scenario}.reclassified.json"
        data = read_json(ROOT / relative)
        require((ROOT / relative).read_bytes() == git_bytes(RECONCILE, relative), "Reconciliation report changed")
        summary = data["summary"]["계"]
        require((summary["in_scope"], summary["decidable"], summary["confirmed_strict"]) == (5, 5, 5),
                "Unexpected v2 reconciliation counts")
        require(summary["ci95_strict"] == [0.566, 1.0] and summary["confirmation_rate_strict"] == 1.0,
                "Unexpected v2 agreement/interval")
        reconciliation[scenario] = {"summary": summary, "provenance": data["source_report"]["provenance"]}
    audit = read_json(ROOT / "evidence/week4_reconcile/d8_removed_audit.json")
    require(audit["removed_by_d8"] == 31 and sum(audit["counts"].values()) == 31, "D8 total differs")
    bt = next(row for row in audit["rows"] if row["package"] == "nav2_bt_navigator")
    require(bt["class"] == "modeling_gap", "bt_navigator was misclassified")
    require(not any(row["class"] == "possible_false_removal" for row in audit["rows"]), "Unreviewed false removal remains")
    scts = read_json(ROOT / "evidence/week4_reconcile/scts_v1_v2.json")["v2"]
    computed = scts["behavior_weight"] * scts["behavior_trust"] + scts["impact_weight"] * scts["impact_trust"]
    require(scts["reachable"] == 6 and math.isclose(computed, 0.69814) and math.isclose(scts["final_scts"], computed),
            "SCTS disagrees with presentation")
    approval = read_json(ROOT / "evidence/week4_seyeon/approval_record.json")
    require(approval["approved_snapshot"] == BASELINE and approval["snapshot_manifest"]["sha256"] == sha(frozen_manifest_bytes),
            "Approval targets a different snapshot")

    demo = verify_demo(ROOT / "evidence/week4_seyeon/gazebo_demo/2026-11-01_run01")
    return {
        "schema": "seyeon-week4-verification-1.0",
        "verified_at": datetime.now(ZoneInfo("Asia/Seoul")).isoformat(),
        "verified_by": "Codex automated verification; user authorization recorded separately",
        "status": "pass_for_pinned_baseline_and_cited_presentation_evidence",
        "baseline": {"id": frozen_manifest["baseline_id"], "snapshot": BASELINE,
                     "manifest_sha256": sha(frozen_manifest_bytes), "verified_entries": 58,
                     "working_week3_data_files_verified": len(frozen_data),
                     "historical_working_manifest_entries": len(current_manifest["files"]),
                     "historical_working_manifest_drift": drift},
        "official_capture": {"manifest_sha256": capture_seal, **capture},
        "goals": {"accepted": accepted, "succeeded": succeeded, "capture_stop_cancel_accepted": len(canceled),
                  "last_goal_terminal_status_recorded": "status" in canceled[0]},
        "v2": {"snapshot": V2, "files": v2_files, "nodes": 249, "edges": 1075, "keyword_edges": 0,
               "reachable_findings": {"in_scope": 5, "rviz_out_of_scope": 1},
               "reported_paths": {"in_scope": 9, "rviz_out_of_scope": 1},
               "scts": scts, "bt_navigator_audit_class": bt["class"],
               "bt_navigator_impact_status": "verified_not_reachable",
               "reconciliation_snapshot": RECONCILE, "reconciliation": reconciliation,
               "d8_counts": audit["counts"],
               "merged_into_working_head": subprocess.run(["git", "merge-base", "--is-ancestor", V2, "HEAD"], cwd=ROOT).returncode == 0},
        "presentation_draft": {"status": "not_provided", "review_scope": "supplied claims and repository evidence only"},
        "gazebo_demo": demo,
        "baseline_capture_rerun": False,
        "presentation_demo_rerun": True,
        "simulation_started_by_verifier": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output and args.output.resolve().is_relative_to(ROOT / "evidence/nav2_official_apt"):
        parser.error("Verification output must be outside sealed captures")
    result = run()
    rendered = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered)
    print(rendered, end="")


if __name__ == "__main__":
    main()
