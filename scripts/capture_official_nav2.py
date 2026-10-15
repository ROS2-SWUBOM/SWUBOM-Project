#!/usr/bin/env python3
"""Capture an apt-installed Nav2 distribution without sourcing a source overlay."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone


APT_PREFIX = Path("/opt/ros/humble")
APT_GLOB = ("ros-humble-navigation2", "ros-humble-nav2-*")


def stamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def command(args, env, timeout=30):
    done = subprocess.run(args, text=True, capture_output=True, env=env, timeout=timeout)
    return {"argv": args, "returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}


def apt_packages(env):
    result = command(["dpkg-query", "-W", "-f=${binary:Package}\\t${Version}\\n", *APT_GLOB], env)
    if result["returncode"]:
        raise RuntimeError(result["stderr"])
    entries = []
    for line in result["stdout"].splitlines():
        package, version = line.split("\t", 1)
        files = Path("/var/lib/dpkg/info") / f"{package}.list"
        entries.append({"apt_package": package, "version": version,
                        "file_list": str(files), "file_list_sha256": sha(files)})
    return sorted(entries, key=lambda item: item["apt_package"])


def snapshot(out: Path, label: str, env) -> dict:
    directory = out / label
    nodes = command(["ros2", "node", "list", "--no-daemon", "--spin-time", "5"], env)
    if nodes["returncode"]:
        raise RuntimeError(nodes["stderr"])
    names = sorted({line.strip() for line in nodes["stdout"].splitlines() if line.strip().startswith("/")})
    write(directory / "commands" / "node_list.json", nodes)
    infos = []
    for name in names:
        result = command(["ros2", "node", "info", name, "--no-daemon", "--spin-time", "5"], env)
        write(directory / "node_info" / (name.strip("/").replace("/", "__") + ".json"), result)
        infos.append({"node": name, "node_info_returncode": result["returncode"]})
    topics = command(["ros2", "topic", "list", "-t", "--no-daemon", "--spin-time", "5"], env)
    write(directory / "commands" / "topic_list.json", topics)
    for topic in ("/cmd_vel", "/cmd_vel_nav", "/navigate_to_pose"):
        result = command(["ros2", "topic", "info", topic, "-v", "--no-daemon", "--spin-time", "5"], env)
        write(directory / "commands" / (topic.strip("/") + "_info.json"), result)
    result = {"captured_at": stamp(), "nodes": infos, "node_count": len(infos),
              "topic_list_returncode": topics["returncode"]}
    write(directory / "summary.json", result)
    return result


def seal(out: Path) -> None:
    files = [{"path": str(p.relative_to(out)), "sha256": sha(p)}
             for p in sorted(out.rglob("*")) if p.is_file() and p.name != "SHA256SUMS.json"]
    write(out / "SHA256SUMS.json", {"algorithm": "sha256", "created_at": stamp(), "files": files})


def initialize_amcl(env: dict[str, str]) -> dict:
    """Use the same clock-stamped, repeated initial-pose protocol as Week 2."""
    os.environ.update(env)
    import rclpy
    from geometry_msgs.msg import PoseWithCovarianceStamped
    from rosgraph_msgs.msg import Clock
    from rclpy.node import Node
    from rclpy.parameter import Parameter
    rclpy.init()
    node = Node("official_nav2_initial_pose", parameter_overrides=[Parameter("use_sim_time", value=True)],
                automatically_declare_parameters_from_overrides=True)
    clock = None
    sub = node.create_subscription(Clock, "/clock", lambda msg: setattr(node, "capture_clock", msg.clock), 10)
    pub = node.create_publisher(PoseWithCovarianceStamped, "/initialpose", 10)
    deadline = time.monotonic() + 30
    while not hasattr(node, "capture_clock") and time.monotonic() < deadline:
        rclpy.spin_once(node, timeout_sec=0.1)
    if not hasattr(node, "capture_clock"):
        node.destroy_subscription(sub); node.destroy_node(); rclpy.shutdown()
        raise RuntimeError("simulation clock unavailable before initial pose")
    for _ in range(3):
        msg = PoseWithCovarianceStamped()
        msg.header.frame_id = "map"
        msg.header.stamp = node.capture_clock
        msg.pose.pose.position.x, msg.pose.pose.position.y = -2.0, -0.5
        msg.pose.pose.orientation.w = 1.0
        msg.pose.covariance[0] = msg.pose.covariance[7] = 0.25
        msg.pose.covariance[35] = 0.0685
        pub.publish(msg)
        rclpy.spin_once(node, timeout_sec=1.0)
    result = {"published_at": stamp(), "frame_id": "map", "covariance": {"x": 0.25, "y": 0.25, "yaw": 0.0685}}
    node.destroy_subscription(sub); node.destroy_node(); rclpy.shutdown()
    return result


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--turtlebot3-model-root", type=Path,
                        help="Extracted official ros-humble-turtlebot3-gazebo prefix")
    parser.add_argument("--extra-apt-prefix", type=Path, action="append", default=[],
                        help="Extracted official apt prefix supplying a missing runtime dependency")
    parser.add_argument("--idle-seconds", type=int, default=35)
    parser.add_argument("--navigation-seconds", type=int, default=35)
    args = parser.parse_args()
    if args.idle_seconds < 30 or args.navigation_seconds < 30:
        parser.error("each observation must be at least 30 seconds")
    out = args.out.resolve()
    if out.exists():
        raise FileExistsError(out)
    env = os.environ.copy()
    env.update({"AMENT_PREFIX_PATH": str(APT_PREFIX), "CMAKE_PREFIX_PATH": str(APT_PREFIX),
                "GAZEBO_PLUGIN_PATH": str(APT_PREFIX / "lib"), "ROS_LOCALHOST_ONLY": "1",
                "ROS_DOMAIN_ID": "95", "GAZEBO_MASTER_URI": "http://127.0.0.1:11395",
                "TURTLEBOT3_MODEL": "waffle"})
    # setup.bash normally supplies these loader paths.  This collector deliberately
    # starts with no source overlay, so restore only the official apt locations.
    extra_prefixes = [path.resolve() for path in args.extra_apt_prefix]
    env["LD_LIBRARY_PATH"] = ":".join((
        *(str(path / "lib") for path in extra_prefixes),
        "/usr/lib/x86_64-linux-gnu/gazebo-11/plugins",
        str(APT_PREFIX / "opt/rviz_ogre_vendor/lib"),
        str(APT_PREFIX / "lib/x86_64-linux-gnu"),
        str(APT_PREFIX / "lib"),
    ))
    model_root = args.turtlebot3_model_root.resolve() if args.turtlebot3_model_root else APT_PREFIX
    model_path = model_root / "share/turtlebot3_gazebo/models"
    if not model_path.is_dir():
        raise FileNotFoundError(f"TurtleBot3 Gazebo models unavailable: {model_path}")
    env["GAZEBO_MODEL_PATH"] = ":".join((
        str(model_path),
        str(APT_PREFIX / "share"),
    ))
    packages = apt_packages(env)
    write(out / "provenance.json", {"captured_at": stamp(), "distribution": "apt", "prefix": str(APT_PREFIX),
        "overlay_forbidden": True, "ament_prefix_path": env["AMENT_PREFIX_PATH"], "ros_domain_id": env["ROS_DOMAIN_ID"],
        "turtlebot3_model_path": str(model_path),
        "extra_official_apt_prefixes": [str(path) for path in extra_prefixes],
        "packages": packages, "package_count": len(packages), "approved_by": None, "baseline_eligible": False})
    launch = ["ros2", "launch", "nav2_bringup", "tb3_simulation_launch.py", "headless:=True", "use_rviz:=False", "use_composition:=False", "use_sim_time:=True"]
    write(out / "launch_command.json", {"argv": launch, "started_at": stamp()})
    log = (out / "launch.log").open("w")
    process = subprocess.Popen(launch, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        time.sleep(45)
        idle = snapshot(out, "nav2_idle", env)
        time.sleep(args.idle_seconds)
        initial = initialize_amcl(env)
        write(out / "navigation_setup.json", initial)
        goal = subprocess.Popen(["ros2", "action", "send_goal", "/navigate_to_pose", "nav2_msgs/action/NavigateToPose",
            "{pose: {header: {frame_id: map}, pose: {position: {x: 1.5, y: -0.5, z: 0.0}, orientation: {w: 1.0}}}}", "--feedback"],
            env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        time.sleep(args.navigation_seconds)
        navigating = snapshot(out, "nav2_navigating", env)
        try:
            goal_out, _ = goal.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(goal.pid, signal.SIGINT); goal_out, _ = goal.communicate(timeout=10)
        write(out / "navigation_goal.json", {"argv": goal.args, "output": goal_out, "returncode": goal.returncode})
        write(out / "completion.json", {"idle": idle, "navigating": navigating,
            "system_coverage": "partial", "claim": "Official apt Nav2 runtime endpoint capture; no source-tree or physical-actuation claim."})
    except Exception as exc:
        write(out / "failure.json", {"at": stamp(), "error": str(exc)})
        raise
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGINT)
            try: process.wait(timeout=20)
            except subprocess.TimeoutExpired: os.killpg(process.pid, signal.SIGTERM); process.wait(timeout=10)
        log.close()
        write(out / "shutdown.json", {"finished_at": stamp(), "launch_returncode": process.returncode})
        seal(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
