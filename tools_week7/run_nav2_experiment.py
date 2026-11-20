#!/usr/bin/env python3
"""Run one real, isolated Nav2 experiment and preserve its evidence.

Week 7 copy of tools_week5/run_nav2_experiment.py. The Week 5 runner is left
unchanged because its hash is part of the Week 5 evidence. Additions:
  * E7: controller_server FollowPath.max_vel_x 0.26 -> 0.078 (consumer /controller_server)
  * --out-root: write runs outside experiments/week5 (same-week E1 controls)
  * applied FollowPath.max_vel_x is read from the live node and verified for every run
  * the active params file is restored to the sealed original after every run
  * evidence archives are namespaced by --out-root so runs never overwrite each other
  * record.json carries this runner's SHA-256 and whether the repo had uncommitted changes
  * navigation_summary.json carries simulator-clock elapsed time and real-time factor
  * E7 manual structural reachability is left PENDING for the independent CRG reviewer
  * E13: same velocity_smoother change with the smoother active (E13A) or not launched
    (E13B1), plus the no-smoother launch with the original file (E13B0) to separate the
    launch effect from the configuration effect. /cmd_vel and /cmd_vel_nav endpoints
    are recorded for every run.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ros2_sbom.collectors.hash_collector import compute_sha256
from scripts.capture_official_nav2 import isolated_env, runtime_bindings, sha, stamp, write
from tools_week5.scan_integrity import scan
PROBE_NAME = "official_nav2_capture_probe"

BASELINE = ROOT / "experiments/week5/_sealed/E1_original/nav2_params.yaml"
PINNED_SHA256 = "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380"
E5_BASELINE = ROOT / "experiments/week5/_sealed/E5_original/waffle.model"
E5_PINNED_SHA256 = "4c57fc31210114cef24ec88408c07a53ece8497c32a0377666e9bc18a3eca30c"
EXPECTED_MAX = {"E1": 0.26, "E2": 0.26, "E3": 0.078, "E4": 0.26, "E5": 0.26, "E7": 0.26,
                "E13A": 0.078, "E13B0": 0.26, "E13B1": 0.078, "E14": 0.26}
EXPECTED_MAX_VEL_X = {"E1": 0.26, "E2": 0.26, "E3": 0.26, "E4": 0.26, "E5": 0.26, "E7": 0.078,
                      "E13A": 0.26, "E13B0": 0.26, "E13B1": 0.26, "E14": 0.26}
EXPECTED_SMOOTHING_HZ = {"E14": 10.0}  # all other conditions: 20.0
NO_SMOOTHER = {"E13B0", "E13B1"}
NO_SMOOTHER_LAUNCH = Path(__file__).resolve().parent / "e13_no_smoother_launch/tb3_simulation_launch.py"


def capture_crg_runtime_graph(run_dir: Path, coverage: str,
                              scope: dict | None = None) -> Path:
    """Capture the live ROS graph in the exact Stage 5 input format."""
    from ros2_sbom.collectors.runtime_graph_collector import collect_live

    package_map = json.loads(
        (ROOT / "config/nav2_node_package_map.json").read_text(encoding="utf-8")
    )
    graph = collect_live(package_map=package_map, filter_infra=True)
    graph["source"] = "week5_live_ros_graph"
    graph["capture"] = {
        "coverage": coverage,
        "launch_profile": "tb3_simulation_launch",
        "missing_components": [],
    }
    if scope:
        graph["capture"]["scope"] = scope
    output = run_dir / "runtime/runtime_graph.json"
    write(output, graph)
    return output


def percentile95(values):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * 0.95) - 1)]


def path_length(points):
    return sum(math.hypot(b["x"] - a["x"], b["y"] - a["y"])
               for a, b in zip(points, points[1:]))


def prepare_target(experiment, target):
    if experiment == "E5":
        original = E5_BASELINE.read_bytes()
        if compute_sha256(E5_BASELINE) != E5_PINNED_SHA256:
            raise ValueError("E5 sealed original differs from the pinned hash")
        before = (b'              <z>\n                <noise type="gaussian">\n'
                  b'                  <mean>0.0</mean>\n                  <stddev>2e-4</stddev>')
        after = before.replace(b"<mean>0.0</mean>", b"<mean>0.2</mean>")
        if original.count(before) != 1:
            raise ValueError("E5 IMU z-axis noise mean is not unique")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(original.replace(before, after))
        return compute_sha256(target)
    original = BASELINE.read_bytes()
    if compute_sha256(BASELINE) != PINNED_SHA256:
        raise ValueError("E1 sealed original differs from the pinned hash")
    if experiment == "E2":
        result = original + b"\n# WEEK5 E2 comment-only change\n"
    elif experiment == "E7":
        before = b"      max_vel_x: 0.26\n"
        after = b"      max_vel_x: 0.078\n"
        if original.count(before) != 1:
            raise ValueError("E7 source FollowPath.max_vel_x is not unique")
        result = original.replace(before, after)
    elif experiment == "E14":
        before = b"    smoothing_frequency: 20.0\n"
        after = b"    smoothing_frequency: 10.0\n"
        if original.count(before) != 1:
            raise ValueError("E14 source smoothing_frequency is not unique")
        result = original.replace(before, after)
    elif experiment in {"E3", "E13A", "E13B1"}:
        before = b"    max_velocity: [0.26, 0.0, 1.0]"
        after = b"    max_velocity: [0.078, 0.0, 1.0]"
        if original.count(before) != 1:
            raise ValueError("E3 source max_velocity is not unique")
        result = original.replace(before, after)
    else:
        result = original
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(result)
    return compute_sha256(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", choices=["E1", "E2", "E3", "E4", "E5", "E7", "E13A", "E13B0", "E13B1", "E14"])
    parser.add_argument("run", choices=[f"{n:02d}" for n in range(1, 10)])
    parser.add_argument("--out-root", type=Path, default=ROOT / "experiments/week5",
                        help="directory that receives <experiment>/run_<nn>")
    parser.add_argument("--seconds", type=float, default=90.0)
    parser.add_argument("--dependencies", type=Path, default=ROOT / "output/gazebo_demo_env")
    parser.add_argument("--domain-id", type=int, default=105)
    parser.add_argument("--gazebo-port", type=int, default=11405)
    args = parser.parse_args()
    if args.seconds < 30:
        parser.error("Capture must be at least 30 seconds")
    deps = args.dependencies.resolve(strict=True)
    run_dir = args.out_root.resolve() / args.experiment / f"run_{args.run}"
    params_file = ROOT / "output/week5/active/nav2_params.yaml"
    target = (ROOT / "output/week5/active/waffle.model" if args.experiment == "E5"
              else params_file)
    baseline = E5_BASELINE if args.experiment == "E5" else BASELINE
    pinned_sha = E5_PINNED_SHA256 if args.experiment == "E5" else PINNED_SHA256
    env = isolated_env(SimpleNamespace(extra_apt_prefix=[deps / "diagnostic/opt/ros/humble"],
        turtlebot3_model_root=deps / "tb3/opt/ros/humble",
        domain_id=args.domain_id, gazebo_port=args.gazebo_port))
    env.update(PYTHONDONTWRITEBYTECODE="1", ROS_LOG_DIR=str(run_dir / "raw/ros_logs"))
    if os.environ.get("SWUBOM_WEEK5_RUN") != sha(__file__):
        env["SWUBOM_WEEK5_RUN"] = sha(__file__)
        os.execve(sys.executable, [sys.executable, "-u", "-B", str(Path(__file__).resolve()), *sys.argv[1:]], env)
    import yaml
    from scripts.official_nav2_observer import Observer

    record_path = run_dir / "record.json"
    if record_path.exists():
        raise FileExistsError(f"Run already has a record; refusing overwrite: {record_path}")
    for name in ("raw", "integrity", "runtime", "gt", "crg"):
        (run_dir / name).mkdir(parents=True, exist_ok=True)
    if args.experiment == "E5":
        prepare_target("E1", params_file)
    observed_sha = prepare_target(args.experiment, target)
    shutil.copyfile(params_file, run_dir / "raw/observed_nav2_params.yaml")
    if args.experiment == "E5":
        shutil.copyfile(target, run_dir / "raw/observed_waffle.model")
    expected = yaml.safe_load(params_file.read_text())["velocity_smoother"]["ros__parameters"]["max_velocity"]
    expected_vel_x = yaml.safe_load(params_file.read_text())["controller_server"]["ros__parameters"]["FollowPath"]["max_vel_x"]
    if expected[0] != EXPECTED_MAX[args.experiment] or expected_vel_x != EXPECTED_MAX_VEL_X[args.experiment]:
        raise ValueError("Prepared YAML does not match the frozen experiment condition")
    version = subprocess.check_output(
        ["dpkg-query", "-W", "-f=${Version}", "ros-humble-nav2-bringup"], text=True).strip()
    project_commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    record = json.loads((ROOT / "experiments/week5/_templates/record_template.json").read_text())
    record.update(experiment_id=args.experiment, run_id=f"run_{args.run}", recorded_at=stamp(),
        recorder="세연 역할 자동 실행기", SWUBOM_commit=project_commit,
        target_commit=f"apt:ros-humble-nav2-bringup@{version}", nav2_package_version=version,
        target_file=str(target), baseline_sha256=pinned_sha, observed_sha256=observed_sha,
        finding_origin="REAL", crg_version_id="crg-v2", integrity_status="UNKNOWN",
        manual_reachability_gt=("NOT_APPLICABLE" if args.experiment in {"E1", "E4"} else
                                "NOT_REACHABLE" if args.experiment == "E5" else
                                "PENDING_INDEPENDENT_REVIEW" if args.experiment in {"E7", "E13A", "E13B0", "E13B1", "E14"}
                                else "REACHABLE"),
        crg_reachability="", gt_label="", runtime_effect_gt="", validity="INVALID",
        invalid_reason="run_incomplete", evidence_source="RUN_LOG", evidence_paths=[],
        navigation_result="NOT_APPLICABLE")
    record["runner_sha256"] = sha(__file__)
    record["repo_uncommitted_changes"] = bool(subprocess.check_output(
        ["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"], text=True).strip())
    record["notes"] = (
        "File owner nav2_bringup; changed SDF region is consumed by "
        "/turtlebot3_imu. CRG output and independent GT pending."
        if args.experiment == "E5"
        else "E13 condition B: velocity_smoother not launched (tools_week7/e13_no_smoother_launch); "
             "controller_server publishes /cmd_vel directly. CRG output and independent GT pending."
        if args.experiment in NO_SMOOTHER
        else "File owner nav2_bringup; changed key velocity_smoother.smoothing_frequency 20->10 Hz, "
             "actual consumer /velocity_smoother. CRG output and independent GT pending."
        if args.experiment == "E14"
        else "File owner nav2_bringup; changed key controller_server.FollowPath.max_vel_x, "
             "actual consumer /controller_server. CRG output and independent GT pending."
        if args.experiment == "E7"
        else "File owner nav2_bringup; actual consumer /velocity_smoother. "
             "CRG output and independent GT pending."
    )
    write(record_path, record)
    process = observer = None
    started = time.monotonic()
    try:
        with socket.socket() as check:
            check.bind(("127.0.0.1", args.gazebo_port))
        affected_regions = (
            [{
                "file": str(target.resolve()),
                "region_id": "imu.angular_velocity.z.noise.mean",
            }]
            if args.experiment == "E5" else []
        )
        integrity = scan(target, baseline, pinned_sha, "nav2_bringup", version,
                         run_dir / "integrity/scan_run", affected_regions)
        record["integrity_status"] = integrity["integrity_status"]
        record["finding_id"] = ",".join(integrity["finding_ids"])
        write(record_path, record)
        launch_target = ([str(NO_SMOOTHER_LAUNCH)] if args.experiment in NO_SMOOTHER
                         else ["nav2_bringup", "tb3_simulation_launch.py"])
        command = ["ros2", "launch", *launch_target, "headless:=True",
                   "use_rviz:=False", "use_composition:=False", "use_sim_time:=True",
                   f"params_file:={params_file.resolve()}"]
        if args.experiment == "E5":
            command.append(f"robot_sdf:={target.resolve()}")
        write(run_dir / "raw/launch_command.json", {"argv": command,
              "environment": {key: env[key] for key in ["ROS_DOMAIN_ID", "ROS_LOCALHOST_ONLY", "GAZEBO_MASTER_URI", "GAZEBO_MODEL_PATH", "LD_LIBRARY_PATH"]}})
        with (run_dir / "raw/launch.log").open("w") as log:
            process = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        print(f"{args.experiment} run_{args.run}: waiting for Nav2 readiness", flush=True)
        from scripts.official_nav2_observer import LIFECYCLE
        observer = Observer(lifecycle_nodes=tuple(n for n in LIFECYCLE if n != "velocity_smoother")
                            if args.experiment in NO_SMOOTHER else LIFECYCLE)
        observer.initialize()
        deadline = time.monotonic() + 60
        states = observer.lifecycle()
        while any(s["id"] != 3 for s in states.values()) and time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError("Launch exited during readiness check")
            observer.spin(1)
            states = observer.lifecycle()
        if any(s["id"] != 3 for s in states.values()):
            raise RuntimeError(f"Lifecycle not active: {states}")
        if args.experiment in NO_SMOOTHER:
            node_names = {n for n, _ in observer.node.get_node_names_and_namespaces()}
            if "velocity_smoother" in node_names:
                raise RuntimeError("velocity_smoother is running in a no-smoother condition")
            observed = None
        else:
            observed = observer.parameter("/velocity_smoother", "max_velocity")
            if observed != expected:
                raise RuntimeError(f"Applied max_velocity differs: {observed} != {expected}")
            observed_hz = observer.parameter("/velocity_smoother", "smoothing_frequency")
            if observed_hz != EXPECTED_SMOOTHING_HZ.get(args.experiment, 20.0):
                raise RuntimeError(f"Applied smoothing_frequency differs: {observed_hz}")
        observed_vel_x = observer.parameter("/controller_server", "FollowPath.max_vel_x")
        observed_plugin = observer.parameter("/controller_server", "FollowPath.plugin")
        observed_speed_xy = observer.parameter("/controller_server", "FollowPath.max_speed_xy")
        if observed_vel_x != expected_vel_x:
            raise RuntimeError(f"Applied FollowPath.max_vel_x differs: {observed_vel_x} != {expected_vel_x}")
        runtime_bindings(run_dir / "runtime", process)
        processes = json.loads((run_dir / "runtime/live_processes.json").read_text())
        param_exe = ("/nav2_controller/controller_server" if args.experiment in NO_SMOOTHER
                     else "/nav2_velocity_smoother/velocity_smoother")
        smoother = [p for p in processes if p["executable"].endswith(param_exe)]
        if len(smoother) != 1:
            raise RuntimeError(f"Cannot identify launched {param_exe} process")
        params = []
        argv = smoother[0]["argv"]
        for index, arg in enumerate(argv[:-1]):
            if arg == "--params-file":
                source = Path(argv[index + 1])
                dest = run_dir / "runtime" / f"effective_params_{len(params):02d}.yaml"
                shutil.copyfile(source, dest)
                params.append({"runtime_path": str(source), "copy": dest.name, "sha256": sha(dest)})
        write(run_dir / "runtime/applied_config.json", {"expected_max_velocity": expected,
              "observed_max_velocity": observed,
              "velocity_smoother_launched": args.experiment not in NO_SMOOTHER,
              "observed_smoothing_frequency": None if args.experiment in NO_SMOOTHER else observed_hz,
              "parameter_file_source_process": param_exe,
              "expected_followpath_max_vel_x": expected_vel_x, "observed_followpath_max_vel_x": observed_vel_x,
              "observed_followpath_plugin": observed_plugin, "observed_followpath_max_speed_xy": observed_speed_xy,
              "parameter_files": params, "lifecycle": states,
              "target_sha256": observed_sha})
        if not params:
            raise RuntimeError("No effective parameter file in velocity_smoother process")
        if args.experiment != "E5":
            # ros2 CLI reads the daemon's cached graph; right after a daemon
            # (re)start, `node list` and `node info` can disagree.  Retry the
            # capture instead of discarding an otherwise valid run.
            capture_errors = []
            for attempt in range(3):
                try:
                    capture_crg_runtime_graph(run_dir, "partial")
                    break
                except RuntimeError as exc:
                    capture_errors.append(str(exc))
                    observer.spin(5)
            else:
                raise RuntimeError("Runtime graph capture failed 3 times: " + " | ".join(capture_errors))
            if capture_errors:
                write(run_dir / "runtime/runtime_graph_capture_retries.json", capture_errors)
        if args.experiment == "E5":
            deadline = time.monotonic() + 20
            required = {("turtlebot3_imu", "/"), ("turtlebot3_diff_drive", "/")}
            while not required.issubset(set(observer.node.get_node_names_and_namespaces())) and time.monotonic() < deadline:
                observer.spin(0.2)
            if not required.issubset(set(observer.node.get_node_names_and_namespaces())):
                raise RuntimeError("Gazebo IMU and diff-drive nodes were not both discovered")
            imu_publishers = observer.node.get_publisher_names_and_types_by_node("turtlebot3_imu", "/")
            drive_subscribers = observer.node.get_subscriber_names_and_types_by_node("turtlebot3_diff_drive", "/")
            imu_subscribers = observer.node.get_subscriptions_info_by_topic("/imu")
            write(run_dir / "runtime/imu_graph.json", {
                "imu_publishers": imu_publishers, "diff_drive_subscribers": drive_subscribers,
                "imu_subscriber_endpoints": [dict(node_name=e.node_name, node_namespace=e.node_namespace)
                                             for e in imu_subscribers],
                "source": "live rclpy ROS graph before adding experiment observer"})
            if not any(name == "/imu" for name, _ in imu_publishers):
                raise RuntimeError("IMU sensor does not publish /imu")
            if not any(name == "/cmd_vel" for name, _ in drive_subscribers):
                raise RuntimeError("Diff-drive control input /cmd_vel was not observed")
            if imu_subscribers:
                raise RuntimeError("/imu has a subscriber; cannot label E5 non-control")
            capture_crg_runtime_graph(
                run_dir,
                "scoped_complete",
                scope={
                    "nodes": ["/turtlebot3_imu", "/turtlebot3_diff_drive"],
                    "interfaces": ["/imu", "/cmd_vel"],
                    "assertions": {
                        "imu_subscriber_count": 0,
                        "diff_drive_subscribes_cmd_vel": True,
                    },
                },
            )
            from sensor_msgs.msg import Imu
            from rclpy.qos import qos_profile_sensor_data
            idle_imu = []
            sub = observer.node.create_subscription(
                Imu, "/imu", lambda msg: idle_imu.append({"at": stamp(), "angular_velocity_z": msg.angular_velocity.z}),
                qos_profile_sensor_data)
            observer.spin(5)
            observer.node.destroy_subscription(sub)
            if len(idle_imu) < 10:
                raise RuntimeError("Insufficient live /imu samples")
            from statistics import mean
            imu_mean = mean(sample["angular_velocity_z"] for sample in idle_imu)
            write(run_dir / "runtime/imu_idle_samples.json", idle_imu)
            write(run_dir / "runtime/imu_idle_summary.json", {"sample_count": len(idle_imu),
                  "angular_velocity_z_mean": imu_mean, "expected_noise_mean": 0.2,
                  "subscriber_count_before_probe": 0})
            if not 0.10 < imu_mean < 0.30:
                raise RuntimeError(f"Changed IMU noise mean was not observed: {imu_mean}")
        endpoints = {}
        for topic in ("/cmd_vel", "/cmd_vel_nav"):
            endpoints[topic] = {
                "publishers": sorted(e.node_name for e in observer.node.get_publishers_info_by_topic(topic)),
                "subscribers": sorted(e.node_name for e in observer.node.get_subscriptions_info_by_topic(topic)
                                      if e.node_name != PROBE_NAME)}
        write(run_dir / "runtime/cmd_vel_endpoints.json", endpoints)
        observer.samples.clear()
        observer.odometry_samples.clear()
        navigation_start = stamp()
        sim_start = observer.clock.sec + observer.clock.nanosec * 1e-9 if observer.clock else None
        wall_start = time.monotonic()
        observer.navigate(1.5, -0.5)
        end = time.monotonic() + args.seconds
        while time.monotonic() < end:
            if process.poll() is not None:
                raise RuntimeError("Launch exited during navigation")
            observer.spin(0.1)
            observer.advance_navigation()
        wall_elapsed = time.monotonic() - wall_start
        sim_end = observer.clock.sec + observer.clock.nanosec * 1e-9 if observer.clock else None
        sim_elapsed = (sim_end - sim_start) if sim_start is not None and sim_end is not None else None
        samples = [s for s in observer.samples if s["topic"] == "/cmd_vel"]
        odom = observer.odometry_samples
        if not samples or len(odom) < 2:
            raise RuntimeError("No /cmd_vel traffic or insufficient /odom samples")
        linear = [s["linear_x"] for s in samples]
        positive = [max(0, x) for x in linear]
        from statistics import mean
        p95 = percentile95(positive)
        nav_positive = [max(0, s["linear_x"]) for s in observer.samples if s["topic"] == "/cmd_vel_nav"]
        nav_p95 = percentile95(nav_positive)
        distance = path_length(odom)
        completions = [e for e in observer.goal_events if e.get("status") == 4]
        goal_time = (completions[0]["finished_monotonic"] - completions[0]["accepted_monotonic"]
                     if completions else None)
        write(run_dir / "runtime/traffic_samples.json", observer.samples)
        write(run_dir / "runtime/odometry_samples.json", odom)
        write(run_dir / "runtime/navigation_goal_events.json", observer.goal_events)
        write(run_dir / "runtime/navigation_summary.json", {
            "navigation_started_at": navigation_start, "capture_seconds": args.seconds,
            "cmd_vel_samples": len(samples), "cmd_vel_nav_samples": sum(s["topic"] == "/cmd_vel_nav" for s in observer.samples),
            "nonzero_cmd_vel_samples": sum(abs(x) > 1e-6 for x in linear),
            "cmd_vel_positive_linear_p95": p95, "cmd_vel_nav_positive_linear_p95": nav_p95,
            "odom_path_length_m": distance, "first_goal_time_s": goal_time,
            "first_goal_time_basis": "wall-clock monotonic",
            "capture_wall_elapsed_s": wall_elapsed, "capture_sim_elapsed_s": sim_elapsed,
            "real_time_factor": (sim_elapsed / wall_elapsed) if sim_elapsed and wall_elapsed else None,
            "goals_accepted": len(observer.goal_events), "goals_succeeded": len(completions)})
        record.update(cmd_vel_mean=mean(linear), cmd_vel_p95=p95,
                      cmd_vel_angular_mean=mean(s["angular_z"] for s in samples),
                      odom_distance_m=distance, goal_time_s=goal_time,
                      navigation_result="SUCCESS" if completions else "TIMEOUT",
                      validity="VALID", invalid_reason="")
        print(f"{args.experiment} run_{args.run}: {len(samples)} /cmd_vel samples, positive p95={p95:.3f}, /cmd_vel_nav p95={nav_p95}", flush=True)
    except BaseException as exc:
        record.update(validity="INVALID", invalid_reason=f"{type(exc).__name__}: {exc}")
        write(run_dir / "failure.json", {"at": stamp(), "error_type": type(exc).__name__, "error": str(exc)})
        raise
    finally:
        if observer:
            try:
                observer.close()
                write(run_dir / "runtime/navigation_goal_events_final.json", observer.goal_events)
            except Exception as exc:
                write(run_dir / "runtime/observer_close_error.json", {"error": str(exc)})
        if process:
            for sig, timeout in [(signal.SIGINT, 20), (signal.SIGTERM, 10), (signal.SIGKILL, 5)]:
                try:
                    os.killpg(process.pid, sig)
                except ProcessLookupError:
                    break
                try:
                    process.wait(timeout=timeout)
                    break
                except subprocess.TimeoutExpired:
                    continue
            write(run_dir / "runtime/shutdown.json", {"at": stamp(), "launch_returncode": process.poll()})
        shutil.copyfile(BASELINE, params_file)
        record["active_params_restored_sha256"] = compute_sha256(params_file)
        if record["active_params_restored_sha256"] != PINNED_SHA256:
            record["notes"] += " WARNING: active params file was not restored to the sealed original."
        record["recorded_at"] = stamp()
        record["notes"] += f" Capture elapsed {time.monotonic() - started:.1f}s."
        # Large raw evidence remains in the local ignored output until the shared
        # Windows folder is available. The archive and its hash are in record.json.
        if args.out_root.resolve() == (ROOT / "experiments/week5").resolve():
            archive_dir = ROOT / "output/week5/evidence"
        else:
            archive_dir = ROOT / "output/week7/evidence" / args.out_root.resolve().name
        archive_dir.mkdir(parents=True, exist_ok=True)
        archive = archive_dir / f"{args.experiment}_run_{args.run}.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            for folder in ("raw", "runtime", "integrity"):
                tar.add(run_dir / folder, arcname=f"{args.experiment}_run_{args.run}/{folder}")
        supporting = [run_dir / "integrity/scan_run/stage4_findings.json",
                      run_dir / "runtime/navigation_summary.json"]
        record["evidence_paths"] = [str(archive), *(str(p) for p in supporting if p.is_file())]
        record["notes"] += f" Local evidence archive SHA-256={compute_sha256(archive)}."
        write(record_path, record)


if __name__ == "__main__":
    main()
