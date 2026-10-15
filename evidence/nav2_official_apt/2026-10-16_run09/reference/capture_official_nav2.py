#!/usr/bin/env python3
"""Capture official apt Nav2 with Week 2 telemetry and explicit acceptance gates.

Requires ROS Humble, Gazebo, TurtleBot3 model data and matching apt libraries.
--extra-apt-prefix accepts official .deb extracts when sudo is unavailable.
Never overwrites a run, writes a human approval, or changes /opt/ros.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
APT_PREFIX = Path("/opt/ros/humble")
APT_GLOB = ("ros-humble-navigation2", "ros-humble-nav2-*", "ros-humble-dwb-*",
            "ros-humble-nav-2d-*", "ros-humble-costmap-queue")
NODE_PACKAGE_MAP = {
    "/amcl": "nav2_amcl", "/behavior_server": "nav2_behaviors",
    "/bt_navigator": "nav2_bt_navigator",
    "/bt_navigator_navigate_through_poses_rclcpp_node": "nav2_behavior_tree",
    "/bt_navigator_navigate_to_pose_rclcpp_node": "nav2_behavior_tree",
    "/controller_server": "nav2_controller", "/gazebo": "gazebo_ros",
    "/global_costmap/global_costmap": "nav2_costmap_2d",
    "/local_costmap/local_costmap": "nav2_costmap_2d",
    "/lifecycle_manager_localization": "nav2_lifecycle_manager",
    "/lifecycle_manager_navigation": "nav2_lifecycle_manager",
    "/map_server": "nav2_map_server", "/planner_server": "nav2_planner",
    "/robot_state_publisher": "robot_state_publisher", "/smoother_server": "nav2_smoother",
    "/turtlebot3_diff_drive": "gazebo_plugins", "/turtlebot3_imu": "gazebo_plugins",
    "/turtlebot3_joint_state": "gazebo_plugins", "/turtlebot3_laserscan": "gazebo_plugins",
    "/velocity_smoother": "nav2_velocity_smoother", "/waypoint_follower": "nav2_waypoint_follower",
}
REMAPPINGS = [
    {"node": "/controller_server", "direction": "publish", "declared": "/cmd_vel", "effective": "/cmd_vel_nav"},
    {"node": "/velocity_smoother", "direction": "subscribe", "declared": "/cmd_vel", "effective": "/cmd_vel_nav"},
    {"node": "/velocity_smoother", "direction": "publish", "declared": "/cmd_vel_smoothed", "effective": "/cmd_vel"},
]


def stamp():
    return datetime.now(ZoneInfo("Asia/Seoul")).isoformat()


def sha(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def command(args, env):
    done = subprocess.run(args, env=env, text=True, capture_output=True, timeout=30)
    if done.returncode:
        raise RuntimeError(f"{args}: {done.stderr}")
    return done.stdout


def isolated_env(args):
    env = os.environ.copy()
    for key in ("COLCON_PREFIX_PATH", "ROS_PACKAGE_PATH", "FASTRTPS_DEFAULT_PROFILES_FILE",
                "FASTDDS_DEFAULT_PROFILES_FILE", "CYCLONEDDS_URI"):
        env.pop(key, None)
    extras = [path.resolve() for path in args.extra_apt_prefix]
    model_root = (args.turtlebot3_model_root or APT_PREFIX).resolve()
    env.update({
        "AMENT_PREFIX_PATH": str(APT_PREFIX), "CMAKE_PREFIX_PATH": str(APT_PREFIX),
        "COLCON_PREFIX_PATH": str(APT_PREFIX), "ROS_DISTRO": "humble", "ROS_LOCALHOST_ONLY": "1",
        "ROS_DOMAIN_ID": str(args.domain_id), "RMW_IMPLEMENTATION": "rmw_fastrtps_cpp",
        "GAZEBO_MASTER_URI": f"http://127.0.0.1:{args.gazebo_port}",
        "GAZEBO_PLUGIN_PATH": str(APT_PREFIX / "lib"),
        "GAZEBO_RESOURCE_PATH": "/usr/share/gazebo-11:" + str(APT_PREFIX / "share"),
        "GAZEBO_MODEL_PATH": str(model_root / "share/turtlebot3_gazebo/models") + ":/usr/share/gazebo-11/models",
        "GAZEBO_MODEL_DATABASE_URI": "", "TURTLEBOT3_MODEL": "waffle",
        "LD_LIBRARY_PATH": ":".join([*(str(path / "lib") for path in extras),
            "/usr/lib/x86_64-linux-gnu/gazebo-11/plugins", str(APT_PREFIX / "opt/rviz_ogre_vendor/lib"),
            str(APT_PREFIX / "lib/x86_64-linux-gnu"), str(APT_PREFIX / "lib")]),
        "PYTHONPATH": ":".join([str(APT_PREFIX / "lib/python3.10/site-packages"),
                                 str(APT_PREFIX / "local/lib/python3.10/dist-packages")]),
        "PATH": str(APT_PREFIX / "bin") + ":/usr/local/bin:/usr/bin:/bin",
    })
    return env


def inventory(out, env):
    """Use dpkg file ownership, not colcon's isolated install layout."""
    rows = command(["dpkg-query", "-W", "-f=${db:Status-Abbrev} ${binary:Package}\\t${Version}\\n", *APT_GLOB], env)
    apt, packages, manifest = [], [], []
    for line in rows.splitlines():
        status_name, version = line.split("\t")
        if not status_name.startswith("ii "):
            continue
        apt_name = status_name[3:].strip()
        files = [Path(p) for p in command(["dpkg-query", "-L", apt_name], env).splitlines()]
        xmls = [p for p in files if p.name == "package.xml" and p.parent.parent == APT_PREFIX / "share"]
        if len(xmls) != 1:
            raise RuntimeError(f"Expected one ROS package.xml for {apt_name}: {xmls}")
        xml_path = xmls[0]
        xml = ET.parse(xml_path).getroot()
        name = xml.findtext("name")
        existing = [p for p in files if p.is_file()]
        hashes = [{"path": str(p), "sha256": sha(p)} for p in existing]
        for entry in hashes:
            manifest.append(dict(entry, apt_package=apt_name, package=name))
        executables = [str(p) for p in existing if p.parent == APT_PREFIX / "lib" / name and os.access(p, os.X_OK)]
        plugins = []
        plugin_libraries = []
        for p in existing:
            if p.suffix == ".xml":
                try:
                    root = ET.parse(p).getroot()
                    libs = ([root] if root.tag == "library" else list(root.iter("library")))
                    if libs:
                        plugins.append(str(p))
                        plugin_libraries.extend(lib.get("path") for lib in libs if lib.get("path"))
                except ET.ParseError:
                    pass
        deps = sorted({(el.text or "").strip() for tag in ("depend", "exec_depend", "run_depend") for el in xml.findall(tag)})
        surface = {"executables": executables, "libraries": [str(p) for p in existing if ".so" in p.name],
                   "launch_files": [str(p) for p in existing if p.parent.name == "launch" and p.suffix == ".py"],
                   "plugin_xml_files": plugins, "plugin_libraries": sorted(set(plugin_libraries)),
                   "python_files": [], "cpp_files": []}
        pkg = {"name": name, "version": xml.findtext("version"), "ecosystem": "ros", "installed": True,
               "apt_package": apt_name, "apt_version": version, "depends": {"exec": deps},
               "licenses": [el.text for el in xml.findall("license")], "runtime_surface": surface,
               "install_metadata": {"install_path": str(APT_PREFIX), "version": xml.findtext("version"), **surface},
               "file_hashes": [{"path": e["path"], "hash": e["sha256"]} for e in hashes]}
        packages.append(pkg)
        apt.append({"apt_package": apt_name, "version": version, "ros_package": name,
                    "package_xml_sha256": sha(xml_path), "files_hashed": len(hashes)})
        ref = out / "reference" / "packages" / name
        for p in [xml_path, *(Path(p) for p in plugins)]:
            target = ref / p.name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(p.read_bytes())
    write(out / "apt_inventory.json", apt)
    write(out / "install_manifest.json", manifest)
    data = {"workspace": str(APT_PREFIX / "share"), "install_dir": str(APT_PREFIX),
            "collection_method": "dpkg_owned_installed_files", "source_tree_available": False,
            "package_count": len(packages), "packages": packages}
    write(out / "stage2_metadata.json", data)
    from ros2_sbom.sbom.sbom_generator import SBOMGenerator
    write(out / "ros2_sbom.cdx.json", SBOMGenerator().generate(data).to_dict())
    return apt, data


def reference_inputs(out, args):
    inputs = []
    bringup = APT_PREFIX / "share/nav2_bringup"
    sources = [Path(__file__), ROOT / "scripts/official_nav2_observer.py",
               ROOT / "ros2_sbom/collectors/runtime_graph_collector.py", ROOT / "config/critical_interfaces_nav2_d9.yaml"]
    sources += [bringup / p for p in ("launch/tb3_simulation_launch.py", "launch/navigation_launch.py",
        "launch/localization_launch.py", "launch/bringup_launch.py", "params/nav2_params.yaml",
        "worlds/world_only.model", "worlds/waffle.model", "urdf/turtlebot3_waffle.urdf",
        "maps/turtlebot3_world.yaml", "maps/turtlebot3_world.pgm")]
    for path in sources:
        target = out / "reference" / path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
        inputs.append({"original_path": str(path), "copy": str(target.relative_to(out)), "sha256": sha(path)})
    archives = args.apt_archive
    if args.extra_apt_prefix or args.turtlebot3_model_root:
        if not archives:
            raise ValueError("Pass --apt-archive for every extracted apt dependency")
    for path in archives:
        details = command(["dpkg-deb", "-f", str(path.resolve()), "Package", "Version"], os.environ)
        inputs.append({"archive": path.name, "sha256": sha(path), "dpkg_metadata": details})
    roots = [*(p.resolve() for p in args.extra_apt_prefix)]
    if args.turtlebot3_model_root:
        roots.append(args.turtlebot3_model_root.resolve())
    dependency_files = [{"root": str(root), "path": str(p.relative_to(root)), "sha256": sha(p)}
                        for root in roots for p in sorted(root.rglob("*")) if p.is_file()]
    write(out / "extra_apt_manifest.json", dependency_files)
    write(out / "input_files.json", inputs)


def runtime_bindings(out, process):
    # Only descendants in our launch process group; no other user's process dump.
    result = []
    for path in Path("/proc").iterdir():
        if not path.name.isdigit():
            continue
        try:
            pid = int(path.name)
            if os.getpgid(pid) != process.pid:
                continue
            argv = (path / "cmdline").read_bytes().decode().strip("\0").split("\0")
            exe = (path / "exe").resolve()
            result.append({"pid": pid, "argv": argv, "executable": str(exe), "sha256": sha(exe)})
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
    write(out / "live_processes.json", result)


def plugin_parameters(observer, out):
    from yaml import safe_load
    cfg = safe_load((ROOT / "config/critical_interfaces_nav2_d9.yaml").read_text())
    mappings = cfg["plugin_composition"]["mappings"]
    entries = []
    for mapping in mappings:
        host = "/" + mapping["host_node"].strip("/")
        alias = mapping["plugin_alias"]
        value = observer.parameter(host, alias + ".plugin")
        expected = mapping["plugin_class"]
        matches = value.replace("::", "/") == expected.replace("::", "/")
        if not matches:
            raise RuntimeError(f"Plugin parameter mismatch: {host} {alias}: {value} != {expected}")
        entries.append(dict(mapping, observed_plugin_class=value, parameter_matches=True, human_approved_by=None))
    write(out / "plugin_composition.json", {"basis": "live GetParameters + installed plugin XML + D9 config",
        "controller_plugins": observer.parameter("/controller_server", "controller_plugins"),
        "behavior_plugins": observer.parameter("/behavior_server", "behavior_plugins"), "mappings": entries})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--turtlebot3-model-root", type=Path)
    parser.add_argument("--extra-apt-prefix", type=Path, action="append", default=[])
    parser.add_argument("--apt-archive", type=Path, action="append", default=[])
    parser.add_argument("--idle-seconds", type=float, default=35)
    parser.add_argument("--navigation-seconds", type=float, default=120)
    parser.add_argument("--domain-id", type=int, default=96)
    parser.add_argument("--gazebo-port", type=int, default=11396)
    args = parser.parse_args()
    if min(args.idle_seconds, args.navigation_seconds) < 30:
        parser.error("Each observation must last at least 30 seconds")
    env = isolated_env(args)
    # DDS and the dynamic loader must see the environment before interpreter startup.
    expected = sha(Path(__file__))
    if os.environ.get("SWUBOM_APT_CAPTURE_ENV") != expected:
        env["SWUBOM_APT_CAPTURE_ENV"] = expected
        os.execve(sys.executable, [sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]], env)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    process = observer = None
    from scripts.official_nav2_observer import Observer, capture, seal
    try:
        with socket.socket() as port_check:
            port_check.bind(("127.0.0.1", args.gazebo_port))
        apt, stage2 = inventory(out, env)
        reference_inputs(out, args)
        mapping = NODE_PACKAGE_MAP
        mapping_path = out / "reference/node_package_map.json"
        write(mapping_path, mapping)
        write(out / "effective_remappings.json", {"source": "installed navigation_launch.py + live_processes.json",
              "scope": "node-specific control topics", "global_remapping_is_invalid": True, "entries": REMAPPINGS})
        provenance = {"captured_at": stamp(), "distribution": "official_apt", "capture_profile": "core",
            "environment": {key: env[key] for key in ("AMENT_PREFIX_PATH", "PYTHONPATH", "LD_LIBRARY_PATH", "ROS_DOMAIN_ID",
                "ROS_LOCALHOST_ONLY", "RMW_IMPLEMENTATION", "GAZEBO_MASTER_URI", "GAZEBO_MODEL_PATH")},
            "project_commit": command(["git", "rev-parse", "HEAD"], env).strip(),
            "collector_sha256": sha(Path(__file__)), "observer_sha256": sha(ROOT / "scripts/official_nav2_observer.py"),
            "stage2_path": str(out / "stage2_metadata.json"), "stage2_sha256": sha(out / "stage2_metadata.json"),
            "mapping_sha256": sha(mapping_path), "sbom_sha256": sha(out / "ros2_sbom.cdx.json"),
            "apt_packages": apt, "package_count": len(apt), "source_overlay_used": False,
            "extra_apt_note": "Official .deb extracts provide model assets and diagnostic_updater 4.0.7; system package database not changed",
            "approved_by": None, "baseline_eligible": False}
        write(out / "provenance.json", provenance)
        launch = ["ros2", "launch", "nav2_bringup", "tb3_simulation_launch.py", "headless:=True", "use_rviz:=False",
                  "use_composition:=False", "use_sim_time:=True"]
        write(out / "launch_command.json", {"argv": launch, "started_at": stamp()})
        with (out / "launch.log").open("w") as log:
            process = subprocess.Popen(launch, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            observer = Observer(snapshot_workers=4)
            observer.initialize()
            write(out / "navigation_setup.json", {"initial_poses": observer.initial_pose_records,
                "clock_qos": "BEST_EFFORT", "finite_amcl_pose_and_map_odom_tf": True})
            deadline = time.monotonic() + 90
            states = observer.lifecycle()
            while any(s["id"] != 3 for s in states.values()) and time.monotonic() < deadline:
                observer.spin(1)
                states = observer.lifecycle()
            if any(s["id"] != 3 for s in states.values()):
                raise RuntimeError(f"Lifecycle readiness failed: {states}")
            print("AMCL pose and map-to-odom transform finite; lifecycle 9/9 active", flush=True)
            runtime_bindings(out, process)
            plugin_parameters(observer, out)
            idle = capture(observer, "nav2_idle", args.idle_seconds, out, mapping, provenance)
            goal = observer.navigate(1.5, -0.5)
            navigating = capture(observer, "nav2_navigating", args.navigation_seconds, out, mapping, provenance, goal)
            valid = (idle["traffic"]["/cmd_vel"]["messages_received"] == 0 and goal["accepted"]
                and navigating["traffic"]["/cmd_vel"]["nonzero_messages_received"] > 0
                and navigating["navigation_feedback_span_seconds"] >= 30
                and navigating["odometry_max_distance_from_start_metres"] > 0.1
                and all(m["node_set_stable_at_boundaries"] and not m["unstarted_nodes"]
                    and all(s["id"] == 3 for s in m["lifecycle_at_end"].values()) for m in (idle, navigating)))
            write(out / "completion.json", {"assigned_scenarios_captured": 2, "assigned_scenarios_total": 2,
                "scenario_contrast_valid": valid, "system_coverage": "partial", "human_approval": None,
                "claim": "Scenario-bounded endpoint, command traffic, navigation feedback and simulated odometry evidence"})
            if not valid:
                raise RuntimeError("Capture acceptance gates failed; preserved as incomplete")
            print("All capture acceptance gates passed", flush=True)
    except BaseException as exc:
        write(out / "failure.json", {"at": stamp(), "type": type(exc).__name__, "error": str(exc)})
        raise
    finally:
        if observer:
            try:
                observer.close()
                write(out / "navigation_goal_events_final.json", observer.goal_events)
            except Exception as exc:
                write(out / "observer_shutdown_error.json", {"error": str(exc)})
        if process:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGINT)
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
            write(out / "shutdown.json", {"finished_at": stamp(), "launch_returncode": process.returncode})
        seal(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
