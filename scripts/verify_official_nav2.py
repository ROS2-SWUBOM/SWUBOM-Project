#!/usr/bin/env python3
"""Independently check sealed Nav2 capture files and raw/derived consistency."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import math
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.official_nav2_observer import FIELDS, digest, PROBE
from ros2_sbom.collectors.runtime_graph_collector import collect_from_dir
import yaml


def verify(directory: Path):
    manifest = json.loads((directory / "SHA256SUMS.json").read_text())
    errors = []
    def check(condition, message):
        if not condition:
            errors.append(message)
    paths = set()
    for entry in manifest["files"]:
        path = directory / entry["path"]
        if not path.resolve().is_relative_to(directory.resolve()):
            raise ValueError("Seal contains a path outside the capture")
        check(path.is_file() and digest(path) == entry["sha256"], f"Hash mismatch: {entry['path']}")
        paths.add(entry["path"])
    actual = {str(p.relative_to(directory)) for p in directory.rglob("*") if p.is_file() and p.name != "SHA256SUMS.json"}
    check(paths == actual, "Seal does not cover exactly the current artifact files")
    provenance = json.loads((directory / "provenance.json").read_text())
    sealed_map = directory / "reference/node_package_map.json"
    mapping = json.loads(sealed_map.read_text())
    check(digest(sealed_map) == provenance["mapping_sha256"], "Mapping differs from captured provenance")
    check(digest(directory / "stage2_metadata.json") == provenance["stage2_sha256"], "Stage 2 reference hash inconsistent")
    check(provenance["source_overlay_used"] is False, "Source overlay used")
    check(provenance["environment"]["AMENT_PREFIX_PATH"] == "/opt/ros/humble", "Unexpected apt prefix")
    check(digest(directory / "ros2_sbom.cdx.json") == provenance["sbom_sha256"], "SBOM hash inconsistent")
    for entry in json.loads((directory / "input_files.json").read_text()):
        if "copy" not in entry:
            continue
        check(digest(directory / entry["copy"]) == entry["sha256"], f"Reference input hash mismatch: {entry['copy']}")
    completion = json.loads((directory / "completion.json").read_text())
    check(completion["scenario_contrast_valid"] is True, "Scenario contrast incomplete")
    check(completion["system_coverage"] == "partial", "Invalid completeness claim")
    check(not (directory / "failure.json").exists(), "Failed run cannot pass")
    check(not (directory / "observer_shutdown_error.json").exists(), "Observer shutdown incomplete")
    check(completion["human_approval"] is None, "Unexpected human approval")
    setup = json.loads((directory / "navigation_setup.json").read_text())
    check(setup["clock_qos"] == "BEST_EFFORT" and setup["finite_amcl_pose_and_map_odom_tf"], "AMCL initialization")
    check(len(setup["initial_poses"]) == 3, "Initial pose was not repeated three times")
    plugins = json.loads((directory / "plugin_composition.json").read_text())
    check(len(plugins["mappings"]) == 7 and all(m["parameter_matches"] for m in plugins["mappings"]), "Plugin composition")
    stage2 = json.loads((directory / "stage2_metadata.json").read_text())
    bom = json.loads((directory / "ros2_sbom.cdx.json").read_text())
    check(len(bom["components"]) == stage2["package_count"], "SBOM/package count mismatch")
    check(all(p["installed"] for p in stage2["packages"]), "Inventory contains uninstalled packages")
    inventories = json.loads((directory / "apt_inventory.json").read_text())
    check(len(inventories) == stage2["package_count"] == provenance["package_count"], "Inventory counts differ")
    install = json.loads((directory / "install_manifest.json").read_text())
    owned = {row["path"]: row for row in install}
    processes = json.loads((directory / "live_processes.json").read_text())
    nav2_processes = [p for p in processes if p["executable"].startswith("/opt/ros/humble/lib/nav2_")]
    check(len(nav2_processes) >= 9, "Nav2 runtime process evidence incomplete")
    for proc in nav2_processes:
        check(proc["sha256"] == owned.get(proc["executable"], {}).get("sha256"), "Runtime binary differs from static inventory")
    for p in stage2["packages"]:
        xml = ET.parse(directory / "reference/packages" / p["name"] / "package.xml").getroot()
        check(xml.findtext("version") == p["version"], "Stage2 package version differs from installed reference")
    for mapping_entry in plugins["mappings"]:
        plugin_dir = directory / "reference/packages" / mapping_entry["plugin_package"]
        # pluginlib's exported name defaults to type when name is omitted.
        class_names = {el.get("name") or el.get("type") for path in plugin_dir.glob("*.xml")
                       for el in ET.parse(path).getroot().iter("class")}
        check(mapping_entry["plugin_class"] in class_names, "Plugin class absent from installed plugin XML")

    summary = {}
    for scenario in ("nav2_idle", "nav2_navigating"):
        sub = directory / scenario
        metadata = yaml.safe_load((sub / "metadata.yaml").read_text())
        graph = json.loads((sub / "runtime_graph.json").read_text())
        rebuilt = collect_from_dir(sub / "node_info", package_map=mapping, filter_infra=True)
        # Unowned nodes are retained in raw evidence but not guessed into the delivery graph.
        rebuilt["nodes"] = [n for n in rebuilt["nodes"] if n["node"] in mapping]
        canonical = lambda g: sorted(g["nodes"], key=lambda n: n["node"])
        check(canonical(graph) == canonical(rebuilt), f"{scenario}: graph differs from raw node info")
        check(graph["capture"]["coverage"] == metadata["assessment"] == "partial", f"{scenario}: coverage claim")
        check(metadata["observation_window_seconds"] >= 30, f"{scenario}: observation under 30 seconds")
        wall = (datetime.fromisoformat(metadata["timestamp_finished"]) - datetime.fromisoformat(metadata["timestamp_started"])).total_seconds()
        check(abs(wall - metadata["observation_window_seconds"]) < 1, f"{scenario}: inconsistent wall/monotonic duration")
        check(metadata["node_set_stable_at_boundaries"], f"{scenario}: node set changed across boundaries")
        check(not metadata["unstarted_nodes"], f"{scenario}: declared nodes missing")
        check(metadata["negative_observations_are_not_refuted"], f"{scenario}: invalid negative evidence")
        check(metadata["interface_observation_coverage"] is None, f"{scenario}: unjustified global interface coverage")
        check(PROBE not in {n["node"] for n in graph["nodes"]}, f"{scenario}: instrumentation entered delivery graph")
        check(metadata["stage2_sha256"] == provenance["stage2_sha256"], f"{scenario}: Stage 2 hash mismatch")
        for phase in ("lifecycle_at_start", "lifecycle_at_end"):
            check(len(metadata[phase]) == metadata["node_activation_coverage_denominator"] and all(n["id"] == 3 for n in metadata[phase].values()), f"{scenario}: lifecycle readiness inconsistent")
        raw = json.loads((sub / "raw_graph.json").read_text())
        raw_names = {n["node"] for n in raw["nodes"]}
        mapped_names = {n["node"] for n in graph["nodes"]}
        unknown = set(metadata["mapping_unresolved"])
        check(raw_names == mapped_names | unknown, f"{scenario}: an observed node disappeared from accounting")
        check(set(mapping) == mapped_names, f"{scenario}: mapped-node population incomplete")
        node_by_name = {node["node"]: node for node in graph["nodes"]}
        for remap in json.loads((directory / "effective_remappings.json").read_text())["entries"]:
            field = {"publish": "publishers", "subscribe": "subscribers"}[remap["direction"]]
            check(remap["effective"] in node_by_name[remap["node"]][field], f"{scenario}: remapping effective endpoint not observed: {remap}")
        scoped_graph = json.loads((sub / "runtime_graph_nav2_only.json").read_text())
        stage2_names = {package["name"] for package in json.loads((directory / "stage2_metadata.json").read_text())["packages"]}
        check(scoped_graph["nodes"] == [node for node in graph["nodes"] if node["package"] in stage2_names], f"{scenario}: Nav2-only scope inconsistent")
        if provenance.get("capture_profile") == "extended20":
            check(len(scoped_graph["nodes"]) >= 20, f"{scenario}: Nav2 node goal not met")
            check(metadata["capture_profile"] == "extended20", f"{scenario}: profile mismatch")
            check(graph["capture"]["launch_profile"] == scenario.replace("nav2_", "nav2_extended_"), f"{scenario}: profile mislabeled as core")
            extension = json.loads((directory / "connected_extensions.json").read_text())
            for path in extension.values():
                for endpoint in path:
                    check(endpoint["topic"] in node_by_name[endpoint["node"]][endpoint["field"]], f"{scenario}: extension disconnected: {endpoint}")
            check("/cmd_vel" not in node_by_name["/turtlebot3_diff_drive"]["subscribers"], f"{scenario}: unmonitored command bypass remains")
            safe_publishers = {node["node"] for node in raw["nodes"] if "/cmd_vel_safe" in node["publishers"]}
            check(safe_publishers == {"/collision_monitor"}, f"{scenario}: unexpected publishers on monitored output")
            timing_path = directory / "observed_timing_parameters.json"
            if timing_path.exists():
                timing = json.loads(timing_path.read_text())
                check(all(value == 20.0 for key, value in timing.items() if key != "/collision_monitor/base_shift_correction"), "Declared simulation heartbeat timing not applied")
                check(timing["/collision_monitor/base_shift_correction"] is False, "Declared collision timing not applied")
        for field in FIELDS:
            kept = sum(len(n[field]) for n in graph["nodes"])
            unfiltered = sum(len(n[field]) for n in raw["nodes"] if n["node"] in mapped_names)
            check(kept == metadata["interface_counts_after_filter"][field], f"{scenario}: filtered {field} count mismatch")
            check(unfiltered - kept == metadata["excluded_interface_counts"].get(field, 0), f"{scenario}: excluded {field} count mismatch")
        samples = json.loads((sub / "traffic_samples.json").read_text())
        check(all(math.isfinite(s[k]) for s in samples for k in ("linear_x", "linear_y", "angular_z")), f"{scenario}: non-finite traffic")
        for topic, stats in metadata["traffic"].items():
            selected = [s for s in samples if s["topic"] == topic]
            nonzero = sum(any(abs(s[k]) > 1e-6 for k in ("linear_x", "linear_y", "angular_z")) for s in selected)
            check(len(selected) == stats["messages_received"] and nonzero == stats["nonzero_messages_received"], f"{scenario}: traffic count mismatch for {topic}")
            check(all(metadata["timestamp_started"] <= s["received_at"] <= metadata["timestamp_finished"] for s in selected), f"{scenario}: sample outside measurement window")
        feedback = json.loads((sub / "navigation_feedback.json").read_text())
        feedback_span = (feedback[-1]["received_monotonic"] - feedback[0]["received_monotonic"]) if len(feedback) > 1 else 0
        if scenario == "nav2_idle":
            check(all(stats["messages_received"] == 0 for stats in metadata["traffic"].values()), "Idle traffic was observed")
        else:
            check(metadata["navigation_goal"]["accepted"] and len(feedback) > 1, "Navigation goal/feedback missing")
            check(feedback_span >= 30, "Navigation feedback covers less than 30 wall seconds")
            odometry = json.loads((sub / "odometry_samples.json").read_text())
            origin = metadata["odometry_start"]
            max_displacement = max((math.hypot(p["x"] - origin["x"], p["y"] - origin["y"]) for p in odometry), default=0)
            check(abs(max_displacement - metadata["odometry_max_distance_from_start_metres"]) < 1e-9, "Odometry maximum displacement inconsistent")
            check(metadata["traffic"]["/cmd_vel"]["nonzero_messages_received"] > 0 and max_displacement > 0.1, "No commanded simulated movement")
            if provenance.get("capture_profile") == "extended20":
                check(metadata["traffic"]["/cmd_vel_safe"]["nonzero_messages_received"] > 0, "No commands on monitored actuator output")
        summary[scenario] = {"observation_window_seconds": metadata["observation_window_seconds"], "observed_nodes": len(raw_names),
                             "mapped_nodes": len(mapped_names), "unknown_nodes": len(unknown),
                             "stage2_owned_nodes": len(scoped_graph["nodes"]),
                             "distinct_stage2_packages": len({node["package"] for node in scoped_graph["nodes"]}),
                             "excluded_infra_endpoint_relations_on_mapped_nodes": sum(metadata["excluded_interface_counts"].values()),
                             "unresolved_ownership_endpoint_relations": sum(len(node[field]) for node in raw["nodes"] if node["node"] in unknown for field in FIELDS),
                             "endpoint_relations": sum(metadata["interface_counts_after_filter"].values()),
                             "cmd_vel_messages": metadata["traffic"]["/cmd_vel"]["messages_received"],
                             "cmd_vel_nonzero_messages": metadata["traffic"]["/cmd_vel"]["nonzero_messages_received"],
                             "traffic": metadata["traffic"],
                             "lifecycle_active_count": len(metadata["lifecycle_at_start"]),
                             "capture_profile": provenance.get("capture_profile", "core"),
                             "simulated_max_displacement_metres": metadata["odometry_max_distance_from_start_metres"],
                             "navigation_feedback_span_seconds": feedback_span}
    if errors:
        raise ValueError("\n".join(errors))
    return {"sealed_files_verified": len(paths), "apt_ros_packages": stage2["package_count"],
            "runtime_binary_inventory_matches": len(nav2_processes), "plugin_composition_verified": 7,
            "scenarios": summary}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", type=Path, help="Outside the sealed run directory")
    args = parser.parse_args()
    result = verify(args.directory)
    result["capture_directory"] = str(args.directory.resolve())
    result["capture_manifest_sha256"] = digest(args.directory / "SHA256SUMS.json")
    result["verified_by"] = "Codex automated technical review"
    result["human_signoff"] = None
    if args.output:
        if args.output.resolve().is_relative_to(args.directory.resolve()):
            parser.error("Verification output must be outside the sealed run")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))
