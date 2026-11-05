#!/usr/bin/env python3
"""Week 2 observer and raw graph capture reused for official apt Nav2.

Adapted from experiments/runtime_scenarios/nav2_week2/run_capture.py.
Uses BEST_EFFORT sensor QoS for Clock/Odometry/Twist; never approves humans.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ros2_sbom.collectors.runtime_graph_collector import build_runtime_graph, parse_node_info

FIELDS = ("publishers", "subscribers", "services", "service_clients", "action_servers", "action_clients")
LIFECYCLE = ("amcl", "map_server", "controller_server", "smoother_server", "planner_server",
             "behavior_server", "bt_navigator", "waypoint_follower", "velocity_smoother")
PROBE = "/official_nav2_capture_probe"


def now():
    return datetime.now(ZoneInfo("Asia/Seoul")).isoformat()


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else _digest_stream(stream)


def _digest_stream(stream):
    result = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        result.update(block)
    return result.hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run_cli(args, directory, label, timeout=25):
    started = now()
    # Humble action list exposes neither --no-daemon nor --spin-time.
    command = ["ros2", *args, *([] if args[0] == "action" else ["--no-daemon", "--spin-time", "5"])]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        result = {"command": command, "started_at": started, "finished_at": now(),
                  "returncode": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr}
    except subprocess.TimeoutExpired as exc:
        result = {"command": command, "started_at": started, "finished_at": now(), "returncode": None,
                  "stdout": (exc.stdout or b"").decode() if isinstance(exc.stdout, bytes) else (exc.stdout or ""),
                  "stderr": "timeout"}
    write_json(directory / "commands" / f"{label}.json", result)
    return result


class Observer:
    def __init__(self, lifecycle_nodes=LIFECYCLE, traffic_topics=("/cmd_vel", "/cmd_vel_nav"), snapshot_workers=4):
        import rclpy
        from rclpy.node import Node
        from rclpy.parameter import Parameter
        from geometry_msgs.msg import Twist, PoseWithCovarianceStamped
        from nav_msgs.msg import Odometry
        from rclpy.qos import qos_profile_sensor_data
        from rosgraph_msgs.msg import Clock
        rclpy.init()
        self.node = Node(PROBE[1:], parameter_overrides=[Parameter("use_sim_time", value=True)],
                         automatically_declare_parameters_from_overrides=True)
        self.samples = []
        self.feedback = []
        self.clock = None
        self.odom = None
        self.odometry_samples = []
        self.goal_handle = None
        self.goal_result = None
        self.goal_events = []
        self.initial_pose_records = []
        self.amcl_pose = None
        self.route = []
        self.route_index = 0
        self.lifecycle_nodes = lifecycle_nodes
        self.traffic_topics = traffic_topics
        self.snapshot_workers = snapshot_workers
        self.node.create_subscription(Clock, "/clock", lambda msg: setattr(self, "clock", msg.clock), qos_profile_sensor_data)
        self.node.create_subscription(Odometry, "/odom", self.record_odometry, qos_profile_sensor_data)
        from rclpy.qos import QoSProfile, DurabilityPolicy
        self.node.create_subscription(PoseWithCovarianceStamped, "/amcl_pose",
            lambda msg: setattr(self, "amcl_pose", msg),
            QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        from tf2_ros import Buffer, TransformListener
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self.node)
        for topic in traffic_topics:
            self.node.create_subscription(Twist, topic, lambda msg, t=topic: self.record_twist(t, msg), qos_profile_sensor_data)
        self.initial_pose_pub = self.node.create_publisher(PoseWithCovarianceStamped, "/initialpose", 10)

    def record_twist(self, topic, msg):
        self.samples.append({"received_monotonic": time.monotonic(), "received_at": now(), "topic": topic,
                             "linear_x": msg.linear.x, "linear_y": msg.linear.y, "angular_z": msg.angular.z})

    def record_odometry(self, msg):
        self.odom = msg.pose.pose
        self.odometry_samples.append({"received_at": now(), "x": self.odom.position.x, "y": self.odom.position.y})

    def spin(self, seconds):
        import rclpy
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            rclpy.spin_once(self.node, timeout_sec=0.05)

    def wait_future(self, future, seconds):
        deadline = time.monotonic() + seconds
        while not future.done() and time.monotonic() < deadline:
            self.spin(0.05)
        if not future.done():
            raise RuntimeError("ROS future timed out")
        return future.result()

    def initialize(self):
        from geometry_msgs.msg import PoseWithCovarianceStamped
        deadline = time.monotonic() + 90
        while (self.clock is None or self.odom is None) and time.monotonic() < deadline:
            self.spin(0.1)
        if self.clock is None or self.odom is None:
            raise RuntimeError("Simulator clock/odometry not available")
        deadline = time.monotonic() + 45
        while self.node.count_subscribers("/initialpose") == 0 and time.monotonic() < deadline:
            self.spin(0.1)
        if self.node.count_subscribers("/initialpose") == 0:
            raise RuntimeError("AMCL initial-pose subscriber unavailable")
        for _ in range(3):
            pose = PoseWithCovarianceStamped()
            pose.header.frame_id = "map"
            pose.header.stamp = self.clock
            pose.pose.pose.position.x = -2.0
            pose.pose.pose.position.y = -0.5
            pose.pose.pose.orientation.w = 1.0
            pose.pose.covariance[0] = pose.pose.covariance[7] = 0.25
            pose.pose.covariance[35] = 0.0685
            self.initial_pose_pub.publish(pose)
            self.initial_pose_records.append({"at": now(), "stamp_sec": pose.header.stamp.sec,
                "stamp_nanosec": pose.header.stamp.nanosec, "x": -2.0, "y": -0.5,
                "covariance_x": 0.25, "covariance_y": 0.25, "covariance_yaw": 0.0685})
            self.spin(1)
        from rclpy.time import Time
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            self.spin(0.1)
            if self.amcl_pose is None:
                continue
            pose = self.amcl_pose.pose.pose
            values = (pose.position.x, pose.position.y, pose.orientation.z, pose.orientation.w,
                      *self.amcl_pose.pose.covariance)
            if all(math.isfinite(value) for value in values) and self.tf_buffer.can_transform("map", "odom", Time()):
                return
        raise RuntimeError("AMCL did not provide a finite pose and map-to-odom transform")

    def lifecycle(self):
        from lifecycle_msgs.srv import GetState
        states = {}
        for name in self.lifecycle_nodes:
            client = self.node.create_client(GetState, f"/{name}/get_state")
            try:
                if not client.wait_for_service(timeout_sec=2):
                    states["/" + name] = {"id": None, "label": "service_unavailable"}
                    continue
                response = self.wait_future(client.call_async(GetState.Request()), 5)
                states["/" + name] = {"id": response.current_state.id, "label": response.current_state.label}
            finally:
                self.node.destroy_client(client)
        return states

    def parameter(self, node_name, name):
        from rcl_interfaces.srv import GetParameters
        client = self.node.create_client(GetParameters, node_name + "/get_parameters")
        try:
            if not client.wait_for_service(timeout_sec=5):
                raise RuntimeError(f"Cannot read parameter {node_name}/{name}")
            response = self.wait_future(client.call_async(GetParameters.Request(names=[name])), 5)
            value = response.values[0]
            if value.type == 1:
                return value.bool_value
            if value.type == 3:
                return value.double_value
            if value.type == 4:
                return value.string_value
            if value.type == 8:
                return list(value.double_array_value)
            if value.type == 9:
                return list(value.string_array_value)
            raise RuntimeError(f"Unexpected parameter type {value.type}: {node_name}/{name}")
        finally:
            self.node.destroy_client(client)

    def navigate(self, x, y):
        from nav2_msgs.action import NavigateToPose
        from rclpy.action import ActionClient
        self.client = ActionClient(self.node, NavigateToPose, "/navigate_to_pose")
        if not self.client.wait_for_server(timeout_sec=10):
            raise RuntimeError("NavigateToPose action server unavailable")
        self.route = [(x, y), (-2.0, -0.5)]
        self.send_next_goal()
        return {"sent_at": now(), "action": "/navigate_to_pose", "route": self.route,
                "execution": "alternate individually accepted goals until observation ends",
                "frame_id": "map", "accepted": True}

    def send_next_goal(self):
        from nav2_msgs.action import NavigateToPose
        x, y = self.route[self.route_index % len(self.route)]
        self.route_index += 1
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = "map"
        goal.pose.header.stamp = self.clock
        goal.pose.pose.position.x = x
        goal.pose.pose.position.y = y
        goal.pose.pose.orientation.w = 1.0
        def feedback(msg):
            self.feedback.append({"received_at": now(), "received_monotonic": time.monotonic(),
                                  "distance_remaining": msg.feedback.distance_remaining,
                                  "position_x": msg.feedback.current_pose.pose.position.x,
                                  "position_y": msg.feedback.current_pose.pose.position.y})
        handle = self.wait_future(self.client.send_goal_async(goal, feedback_callback=feedback), 10)
        if not handle.accepted:
            raise RuntimeError("Navigation goal rejected")
        self.goal_handle = handle
        self.goal_result = handle.get_result_async()
        self.goal_events.append({"accepted_at": now(), "accepted_monotonic": time.monotonic(),
                                 "x": x, "y": y, "accepted": True})

    def advance_navigation(self):
        if self.goal_result and self.goal_result.done():
            status = self.goal_result.result().status
            self.goal_events[-1].update({"finished_at": now(), "finished_monotonic": time.monotonic(), "status": status})
            if status != 4:
                raise RuntimeError(f"Navigation goal failed with action status {status}")
            self.send_next_goal()

    def close(self):
        import rclpy
        try:
            if self.goal_handle and self.goal_result and not self.goal_result.done():
                response = self.wait_future(self.goal_handle.cancel_goal_async(), 10)
                self.goal_events[-1]["cancel_requested_by_capture"] = True
                self.goal_events[-1]["cancel_accepted"] = bool(response.goals_canceling)
                self.spin(1)
        finally:
            self.node.destroy_node()
            rclpy.shutdown()


def snapshot(directory, mapping, workers=4):
    listing = run_cli(["node", "list"], directory, "node_list")
    if listing["returncode"] != 0:
        raise RuntimeError("ros2 node list failed")
    names = [line.strip() for line in listing["stdout"].splitlines() if line.strip().startswith("/")]
    if len(names) != len(set(names)):
        raise RuntimeError("Duplicate node identities make ownership ambiguous")
    excluded = [name for name in names if name == PROBE or name.startswith("/_ros2cli")]
    names = sorted(set(names) - set(excluded))
    directory.joinpath("node_list.txt").write_text(listing["stdout"])
    def node_info(name):
        label = name.lstrip("/").replace("/", "__")
        result = run_cli(["node", "info", name], directory, label)
        if result["returncode"] != 0 or result["stdout"].splitlines()[0:1] != [name]:
            raise RuntimeError(f"Invalid node-info dump for {name}: {result['stderr']}")
        directory.joinpath("node_info").mkdir(exist_ok=True)
        directory.joinpath("node_info", label + ".txt").write_text(result["stdout"])
        return parse_node_info(result["stdout"], name, filter_infra=False)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        raw = list(pool.map(node_info, names))
    for args, label in ((["topic", "list", "-t"], "topic_list"),
                        (["service", "list", "-t"], "service_list"),
                        (["topic", "info", "/cmd_vel", "-v"], "cmd_vel_endpoints"),
                        (["topic", "info", "/cmd_vel_nav", "-v"], "cmd_vel_nav_endpoints")):
        result = run_cli(args, directory, label)
        if result["returncode"] != 0:
            raise RuntimeError(f"Supplementary CLI command failed: {result['command']}")
    unresolved = [info for info in raw if info["node"] not in mapping]
    for info in unresolved:
        info["package"] = None
    mapped = [info for info in raw if info["node"] in mapping]
    filtered = [parse_node_info(directory.joinpath("node_info", info["node"].lstrip("/").replace("/", "__") + ".txt").read_text(),
                               info["node"], filter_infra=True) for info in mapped]
    counts_raw = Counter({field: sum(len(n[field]) for n in mapped) for field in FIELDS})
    counts_filtered = Counter({field: sum(len(n[field]) for n in filtered) for field in FIELDS})
    write_json(directory / "unresolved_nodes.json", unresolved)
    write_json(directory / "raw_graph.json", {"nodes": [dict(info, package=mapping.get(info['node'])) for info in raw],
                                              "source": "runtime_ros_graph", "remappings": []})
    return build_runtime_graph(filtered, package_map=mapping), {"observed_nodes": names,
            "excluded_instrumentation_nodes": excluded, "mapping_unresolved": [n["node"] for n in unresolved],
            "interface_counts_before_filter": dict(counts_raw), "interface_counts_after_filter": dict(counts_filtered),
            "excluded_interface_counts": dict(counts_raw - counts_filtered)}


def capture(observer, scenario, seconds, out, mapping, provenance_data, goal=None):
    directory = out / scenario
    directory.mkdir()
    start_states = observer.lifecycle()
    if any(state["id"] != 3 for state in start_states.values()):
        raise RuntimeError(f"Lifecycle nodes not all active: {start_states}")
    observer.samples.clear()
    observer.feedback.clear()
    observer.odometry_samples.clear()
    started_at = now()
    started = time.monotonic()
    pose_start = {"x": observer.odom.position.x, "y": observer.odom.position.y}
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(snapshot, directory, mapping, observer.snapshot_workers)
        while time.monotonic() - started < seconds or not future.done():
            observer.spin(0.05)
            if scenario == "nav2_navigating" and time.monotonic() - started < seconds:
                observer.advance_navigation()
        graph, details = future.result()
    finished = time.monotonic()
    finished_at = now()
    samples = list(observer.samples)
    feedback = list(observer.feedback)
    odometry_samples = list(observer.odometry_samples)
    pose_end = {"x": observer.odom.position.x, "y": observer.odom.position.y}
    end_states = observer.lifecycle()
    observer.spin(1)
    ending_nodes = sorted("/" + "/".join((ns.strip("/"), name)).strip("/")
                          for name, ns in observer.node.get_node_names_and_namespaces() if name != PROBE[1:] and not name.startswith("_"))
    write_json(directory / "node_list_end.json", ending_nodes)
    write_json(directory / "traffic_samples.json", samples)
    write_json(directory / "navigation_feedback.json", feedback)
    write_json(directory / "navigation_goal_events.json", observer.goal_events if goal else [])
    write_json(directory / "odometry_samples.json", odometry_samples)
    stats = {}
    for topic in observer.traffic_topics:
        selected = [s for s in samples if s["topic"] == topic]
        moving = sum(any(abs(s[k]) > 1e-6 for k in ("linear_x", "linear_y", "angular_z")) for s in selected)
        stats[topic] = {"messages_received": len(selected), "nonzero_messages_received": moving,
                        "observed_receiver_rate_per_wall_second": len(selected) / (finished - started),
                        "observation": "traffic_observed" if selected else "not_observed_in_partial_capture"}
    missing = sorted(set(mapping) - set(details["observed_nodes"]))
    status = observer.goal_result.result().status if observer.goal_result and observer.goal_result.done() else None
    feedback_span = (feedback[-1]["received_monotonic"] - feedback[0]["received_monotonic"]) if len(feedback) > 1 else 0
    metadata = {"scenario": scenario, "timestamp_started": started_at, "timestamp_finished": finished_at,
                "observation_window_seconds": finished - started, "assessment": "partial", "environment_kind": "gazebo_simulation",
                "hardware_connection": False, "expected_nodes": sorted(mapping), "expected_nodes_basis": "Installed launch + source-defined auxiliary nodes + SDF plugins; excludes unowned dynamic TF listeners",
                **details, "unstarted_nodes": [{"node": n, "reason": "declared_in_profile_but_not_discovered"} for n in missing],
                "unexpected_nodes": sorted(set(details["observed_nodes"]) - set(mapping)),
                "node_discovery_coverage": (len(mapping) - len(missing)) / len(mapping),
                "node_activation_coverage": sum(v["id"] == 3 for v in start_states.values()) / len(observer.lifecycle_nodes),
                "node_activation_coverage_denominator": len(observer.lifecycle_nodes), "lifecycle_at_start": start_states, "lifecycle_at_end": end_states,
                "capture_profile": provenance_data.get("capture_profile", "core"),
                "capture_cli_workers": observer.snapshot_workers,
                "interface_observation_coverage": None, "interface_observation_coverage_reason": "No validated complete expected endpoint denominator; static 98-edge artifact is not presumed identical",
                "scenario_coverage": None, "scenario_coverage_reason": "Assigned two-scenario completion is recorded separately from system completeness",
                "traffic": stats, "odometry_start": pose_start, "odometry_end": pose_end,
                "odometry_displacement_metres": math.hypot(pose_end["x"] - pose_start["x"], pose_end["y"] - pose_start["y"]),
                "odometry_max_distance_from_start_metres": max((math.hypot(p["x"] - pose_start["x"], p["y"] - pose_start["y"]) for p in odometry_samples), default=0),
                "navigation_goal": goal, "navigation_result_status_at_capture_end": status,
                "navigation_feedback_count": len(feedback), "raw_evidence_dir": str(directory.relative_to(ROOT)),
                "navigation_feedback_span_seconds": feedback_span,
                "instrumentation_qos": "Twist/Odometry/Clock receive using qos_profile_sensor_data; traffic counters measure this subscriber, not publisher performance",
                "stage2_sha256": provenance_data["stage2_sha256"], "package_map_sha256": provenance_data["mapping_sha256"],
                "node_set_stable_at_boundaries": details["observed_nodes"] == ending_nodes,
                "negative_observations_are_not_refuted": True,
                "remapping_observation": "Recorded launch/process arguments; node info provides effective names only"}
    profile = provenance_data.get("capture_profile", "core")
    launch_profile = scenario if profile == "core" else scenario.replace("nav2_", "nav2_extended_")
    graph["capture"] = {"coverage": "partial", "launch_profile": launch_profile, "missing_components": missing,
                        "observation_window_seconds": finished - started, "metadata": str((directory / "metadata.yaml").relative_to(ROOT)),
                        "mapping_unresolved": details["mapping_unresolved"], "stage2_sha256": provenance_data["stage2_sha256"]}
    import yaml
    (directory / "metadata.yaml").write_text(yaml.safe_dump(metadata, allow_unicode=True, sort_keys=False))
    write_json(directory / "runtime_graph.json", graph)
    nav2_names = {pkg["name"] for pkg in json.loads(Path(provenance_data["stage2_path"]).read_text())["packages"]}
    nav2_graph = dict(graph, nodes=[node for node in graph["nodes"] if node["package"] in nav2_names])
    write_json(directory / "runtime_graph_nav2_only.json", nav2_graph)
    print(f"{scenario}: {len(details['observed_nodes'])} observed / {len(graph['nodes'])} mapped / {len(nav2_graph['nodes'])} Stage-2-owned nodes; traffic {stats}", flush=True)
    return metadata


def seal(out):
    entries = [{"path": str(path.relative_to(out)), "sha256": digest(path)}
               for path in sorted(out.rglob("*")) if path.is_file() and path.name != "SHA256SUMS.json"]
    write_json(out / "SHA256SUMS.json", {"algorithm": "sha256", "created_at": now(), "files": entries})
