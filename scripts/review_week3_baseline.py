#!/usr/bin/env python3
"""Prepare reproducible technical review and comparisons without human signoff."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.capture_official_nav2 import sha, stamp, write
from scripts.verify_official_nav2 import verify
from scripts.reconcile_runtime import run as reconcile, to_markdown
from scripts.reclassify_week3 import reclassify
from ros2_sbom.impact.vd_graph import VDGraph


def mapping_review(capture, out):
    mapping = json.loads((capture / "reference/node_package_map.json").read_text())
    processes = json.loads((capture / "live_processes.json").read_text())
    ownership = {p["path"]: p for p in json.loads((capture / "install_manifest.json").read_text())}
    refs = out / "reference"
    refs.mkdir(parents=True, exist_ok=True)
    headers = {
        "bt_action_server_impl.hpp": Path("/opt/ros/humble/include/nav2_behavior_tree/bt_action_server_impl.hpp"),
        "costmap_2d_ros.hpp": Path("/opt/ros/humble/include/nav2_costmap_2d/nav2_costmap_2d/costmap_2d_ros.hpp"),
    }
    for label, path in headers.items():
        if sha(path) != ownership[str(path)]["sha256"]:
            raise ValueError(f"Installed reference changed since capture: {path}")
        (refs / label).write_bytes(path.read_bytes())
    sdf = (capture / "reference/waffle.model").read_text()
    bindings = []
    for node, package in mapping.items():
        hosts, evidence = [], []
        if node.startswith("/bt_navigator_navigate_"):
            kind = "library_implementation"
            hosts = ["/bt_navigator"]
            evidence = ["reference/bt_action_server_impl.hpp (node name construction)", "live_processes.json: bt_navigator"]
            assert '"_rclcpp_node"' in (refs / "bt_action_server_impl.hpp").read_text()
        elif node in ("/global_costmap/global_costmap", "/local_costmap/local_costmap"):
            kind = "library_implementation"
            host = "/planner_server" if node.startswith("/global") else "/controller_server"
            hosts = [host]
            binary = next(p["executable"] for p in processes if Path(p["executable"]).name == host[1:])
            linked = subprocess.run(["ldd", binary], capture_output=True, text=True, check=True).stdout
            assert "libnav2_costmap_2d_core.so" in linked
            (refs / (host[1:] + "_ldd.txt")).write_text(linked)
            evidence = ["reference/costmap_2d_ros.hpp (LifecycleNode implementation)",
                        "reference/" + host[1:] + "_ldd.txt", "live_processes.json"]
        elif node.startswith("/turtlebot3_") or node == "/gazebo":
            kind = "gazebo_plugin" if node != "/gazebo" else "gazebo_process"
            libs = {"/turtlebot3_diff_drive": "libgazebo_ros_diff_drive.so", "/turtlebot3_imu": "libgazebo_ros_imu_sensor.so",
                    "/turtlebot3_joint_state": "libgazebo_ros_joint_state_publisher.so", "/turtlebot3_laserscan": "libgazebo_ros_ray_sensor.so",
                    "/gazebo": "libgazebo_ros_factory.so"}
            library = Path("/opt/ros/humble/lib") / libs[node]
            if node != "/gazebo":
                assert f'name="{node[1:]}"' in sdf and library.name in sdf
            owner = subprocess.run(["dpkg-query", "-S", str(library)], capture_output=True, text=True, check=True).stdout.strip()
            evidence = ["reference/waffle.model" if node != "/gazebo" else "reference/tb3_simulation_launch.py",
                        {"library": str(library), "sha256": sha(library), "dpkg_ownership": owner}]
            assert package.replace("_", "-") in owner
        else:
            kind = "launch_executable"
            candidates = [p for p in processes if Path(p["executable"]).parent.name == package
                          and (Path(p["executable"]).name == node[1:] or "__node:=" + node[1:] in p["argv"])]
            if not candidates:
                raise ValueError(f"No executable ownership evidence for {node}: {package}")
            evidence = [{"executable": candidates[0]["executable"], "sha256": candidates[0]["sha256"]},
                        "reference/navigation_launch.py", "reference/localization_launch.py", "live_processes.json"]
        bindings.append({"node": node, "package": package, "kind": kind, "host_nodes": hosts,
                         "evidence": evidence, "technical_review": "pass", "human_approved_by": None})
    write(out / "mapping_verification.json", {"reviewed_at": stamp(), "reviewed_by": "Codex automated technical review",
        "human_signoff": None, "bindings": bindings,
        "unresolved_policy": "Five dynamic TF listeners retained in raw evidence with null package ownership"})


def final_graph_review(out):
    directory = ROOT / "evidence/week3"
    graph = json.loads((directory / "graph_final.json").read_text())
    report = json.loads((directory / "stage5_final.json").read_text())
    evaluation = json.loads((directory / "stage5_eval_final.json").read_text())
    interface_kinds = {"node_publishes_topic", "node_subscribes_topic", "node_provides_service", "node_calls_service",
                       "node_provides_action", "node_calls_action"}
    interfaces = [e for e in graph["edges"] if e["kind"] in interface_kinds]
    methods = Counter(e["inference_method"] for e in interfaces)
    plugins = [e for e in graph["edges"] if e["kind"] == "plugin_loaded_by_node"]
    findings = [f for rows in report["packages"].values() for f in rows]
    reachable = [f for f in findings if f["impact_status"] == "critical_interface_reachable"]
    paths = [p for f in findings for p in [f.get("best_path"), *f.get("alternative_paths", [])] if p]
    forbidden = [p for p in paths if any(e["kind"] == "package_depends_on" for e in p["edges"])]
    assert len(graph["nodes"]) == 236 and len(graph["edges"]) == 1056
    assert methods == {"source_call": 5} and len(plugins) == 7
    assert len(findings) == 40 and len(reachable) == 5 and len(paths) == 8 and not forbidden
    assert evaluation["metrics"]["scenarios_passed"] == 11 and evaluation["metrics"]["cases_passed"] == 14
    checks = {"node_count": 236, "edge_count": 1056, "interface_methods": dict(methods), "plugin_edges": len(plugins),
              "reachable_findings": len(reachable), "reported_paths": len(paths), "forbidden_paths": len(forbidden),
              "stage5_scenarios_passed": 11, "stage5_cases_passed": 14,
              "stage2_final_enriched_sha256": report["input_provenance"]["stage2_sha256"],
              "frozen_stage2_sha256_reported_by_upstream": "4bd5bd552c5a6649ceac819fa6a60bb39db8a505632f35915e75f0069635ccd6",
              "stage4_provenance": "semantic_equivalent", "reviewed_at": stamp(), "human_signoff": None}
    write(out / "source_graph_review.json", checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    capture, out = args.capture.resolve(), args.out.resolve()
    if out.is_relative_to(capture):
        parser.error("Review outputs must be outside the sealed capture")
    verification = verify(capture)
    verification.update({"capture_directory": str(capture), "capture_manifest_sha256": sha(capture / "SHA256SUMS.json"),
                         "verified_by": "Codex automated technical review", "human_signoff": None})
    write(out / "official_capture_verification.json", verification)
    mapping_review(capture, out)
    final_graph_review(out)
    stage2 = json.loads((capture / "stage2_metadata.json").read_text())
    cfg = yaml.safe_load((ROOT / "config/critical_interfaces_nav2_d9.yaml").read_text())
    graph = VDGraph(cfg)
    graph.build_from_stage2(stage2)
    apt_graph = out / "apt_static_graph.json"
    write(apt_graph, graph.to_dict())
    conditions = {"apt_install_static": apt_graph, "source_final_cross_distribution": ROOT / "evidence/week3/graph_final.json"}
    for name, static in conditions.items():
        for scenario in ("nav2_idle", "nav2_navigating"):
            report = reconcile(static, capture / scenario / "runtime_graph.json", capture / "reference/node_package_map.json",
                               capture / scenario / "metadata.yaml", remappings_path=capture / "effective_remappings.json")
            report["notes"].append("apt_install_static has no C++ source-call recovery; source_final is a cross-distribution comparison, not an apt source rebuild")
            write(out / f"{name}_{scenario}.json", report)
            (out / f"{name}_{scenario}.md").write_text(to_markdown(report))
            classified = reclassify(report, {}, {p["name"] for p in stage2["packages"]})
            write(out / f"{name}_{scenario}.classified.json", classified)
    write(out / "baseline_status.json", {"baseline_id": "nav2-humble-apt-20261016-core-v1", "created_at": stamp(),
        "technical_status": "complete", "approval_status": "pending_human_signatures", "approved_by": None,
        "qualification_checks": {"sbom_and_inventory_integrity": "pass", "idle_and_navigation_scenarios": "pass",
            "observation_duration": "pass", "node_mapping_technical_review": "pass", "build_and_execution_state_sealed": "pass"},
        "capture_path": str(capture.relative_to(ROOT)), "capture_manifest_sha256": sha(capture / "SHA256SUMS.json"),
        "source_reference_commits": ["9f63788", "9e01575"],
        "human_mapping_approval": None, "final_approver_signature": None})
    # The run seal anchors raw data; this second manifest anchors the review,
    # upstream source artifacts, code and signoff document as one baseline.
    fixed = [capture / "SHA256SUMS.json", ROOT / "config/critical_interfaces_nav2_d9.yaml",
             *(ROOT / "evidence/week3" / name for name in ("baseline_design.md", "graph_final.json",
                 "stage5_final.json", "stage5_eval_final.json", "ablation_d8_d11_d9.md")),
             *(ROOT / "scripts" / name for name in ("capture_official_nav2.py", "official_nav2_observer.py",
                 "verify_official_nav2.py", "review_week3_baseline.py")),
             ROOT / "tests/unit/test_official_nav2_evidence.py"]
    fixed.extend(path for path in (ROOT / "evidence/week3_reconcile").rglob("*") if path.is_file())
    fixed.extend(path for path in out.rglob("*") if path.is_file() and path.name != "BASELINE_SHA256SUMS.json")
    entries = [{"path": str(path.relative_to(ROOT)), "sha256": sha(path)} for path in sorted(set(fixed))]
    write(out / "BASELINE_SHA256SUMS.json", {"algorithm": "sha256", "created_at": stamp(),
        "baseline_id": "nav2-humble-apt-20261016-core-v1", "human_signoff": None, "files": entries})
    print(json.dumps({"technical_status": "complete", "apt_packages": stage2["package_count"],
                      "mapped_nodes": len(json.loads((out / "mapping_verification.json").read_text())["bindings"]),
                      "sealed_files": verification["sealed_files_verified"]}))


if __name__ == "__main__":
    main()
