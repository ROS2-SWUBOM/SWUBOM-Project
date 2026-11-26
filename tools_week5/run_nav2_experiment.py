#!/usr/bin/env python3
"""Run one real, isolated Week 5 Nav2 experiment and preserve its evidence."""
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
import threading
import time
import difflib
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ros2_sbom.collectors.hash_collector import compute_sha256
from scripts.capture_official_nav2 import isolated_env, runtime_bindings, sha, stamp, write
from tools_week5.scan_integrity import scan

BASELINE = ROOT / "experiments/week5/_sealed/E1_original/nav2_params.yaml"
PINNED_SHA256 = "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380"
E5_BASELINE = ROOT / "experiments/week5/_sealed/E5_original/waffle.model"
E5_PINNED_SHA256 = "4c57fc31210114cef24ec88408c07a53ece8497c32a0377666e9bc18a3eca30c"
EXPECTED_MAX = {"E1": 0.26, "E2": 0.26, "E3": 0.078, "E4": 0.26, "E5": 0.26}
DEFAULT_OUT_ROOT = ROOT / "experiments/week5"
# Consumer of the mutated region (velocity_smoother) and its upstream control producer.
CLI_WORKERS = 2  # 6 parallel probes starved TF on the 4-core VM
PARAM_DUMP_NODES = ("/velocity_smoother", "/controller_server")
# Code whose state must be committed for a run outside week5 to be reproducible.
CODE_PATHS = ("tools_week5", "scripts", "ros2_sbom", "config")
ENV_PACKAGES = ("ros-humble-nav2-bringup", "ros-humble-nav2-velocity-smoother",
                "ros-humble-nav2-controller", "ros-humble-gazebo-ros", "gazebo")

# Revalidation request layout name -> path inside the run folder (files keep the
# names the collector has always used; this map is the manifest).
MANIFEST_LAYOUT = {
    "record.json": "record.json",
    "environment.json": "environment.json",
    "mutation/original": "{baseline}",
    "mutation/modified": "raw/observed_{target_name}",
    "mutation/mutation.diff": "raw/mutation.diff",
    "mutation/hashes.json": "raw/hashes.json",
    "integrity/stage2_metadata.json": "integrity/scan_run/stage2_metadata.json",
    "integrity/stage4_findings.json": "integrity/scan_run/stage4_findings.json",
    "runtime/runtime_graph.json": "runtime/runtime_graph.json",
    "runtime/runtime_graph_pre_nav.json": "runtime/runtime_graph_pre_nav.json",
    "runtime/raw/driving": "runtime/raw/driving",
    "runtime/raw/pre_nav": "runtime/raw/pre_nav",
    "runtime/raw/node_list.txt": "runtime/raw/driving/node_list.txt",
    "runtime/raw/node_info/": "runtime/raw/driving/node_info",
    "runtime/raw/topic_list.txt": "runtime/raw/driving/topic_list.txt",
    "runtime/raw/cmd_vel_info.txt": "runtime/raw/driving/cmd_vel_info.txt",
    "runtime/raw/cmd_vel_nav_info.txt": "runtime/raw/driving/cmd_vel_nav_info.txt",
    "runtime/raw/params/velocity_smoother.yaml": "runtime/raw/driving/params/velocity_smoother.yaml",
    "runtime/driving_snapshot_window.json": "runtime/driving_snapshot_window.json",
    "runtime/live_processes.json": "runtime/live_processes.json",
    "runtime/applied_config.json": "runtime/applied_config.json",
    "runtime/effective_params_00.yaml": "runtime/effective_params_00.yaml",
    "runtime/launch_command.json": "raw/launch_command.json",
    "runtime/launch.log": "raw/launch.log",
    "runtime/traffic_samples.json": "runtime/traffic_samples.json",
    "runtime/odometry_samples.json": "runtime/odometry_samples.json",
    "runtime/navigation_summary.json": "runtime/navigation_summary.json",
    "runtime/navigation_goal_events_final.json": "runtime/navigation_goal_events_final.json",
    "runtime/shutdown.json": "runtime/shutdown.json",
}


def capture_environment(env: dict, args, project_commit: str, dirty: list[str]) -> dict:
    def out(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, env=env,
                                  timeout=20).stdout.strip()
        except (OSError, subprocess.TimeoutExpired) as exc:
            return f"unavailable: {exc}"

    os_release = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines()
                      if "=" in line)
    return {
        "captured_at": stamp(),
        "os": os_release.get("PRETTY_NAME", "").strip('"'),
        "kernel": os.uname().release,
        "python": sys.version.split()[0],
        "ros_distro": env.get("ROS_DISTRO"),
        "packages": {pkg: out(["dpkg-query", "-W", "-f=${Version}", pkg]) for pkg in ENV_PACKAGES},
        "gzserver": out(["gzserver", "--version"]).splitlines()[0:1],
        "swubom_commit": project_commit,
        "swubom_code_dirty_paths": dirty,
        "runner": {"path": "tools_week5/run_nav2_experiment.py", "sha256": sha(__file__)},
        "dependencies": str(args.dependencies),
        "ros_domain_id": args.domain_id,
        "gazebo_port": args.gazebo_port,
        "capture_seconds": args.seconds,
        "driving_snapshot_delay_s": args.driving_snapshot_delay,
    }


def write_manifest(run_dir: Path, baseline: Path, target: Path) -> None:
    entries = {}
    for name, rel in MANIFEST_LAYOUT.items():
        rel = rel.format(baseline="", target_name=target.name)
        path = baseline if rel == "" else run_dir / rel
        entry = {"path": str(path) if rel == "" else rel, "exists": path.exists()}
        if path.is_file():
            entry["sha256"] = compute_sha256(path)
        elif path.is_dir():
            entry["files"] = sum(1 for p in path.rglob("*") if p.is_file())
        entries[name] = entry
    write(run_dir / "manifest.json", {
        "note": "Request layout name -> actual file in this run (collector names kept).",
        "missing": [k for k, v in entries.items() if not v["exists"]],
        "entries": entries})


def dump_ros_cli(dest: Path, timeout: float = 20.0) -> dict:
    """Save raw `ros2` CLI output so every runtime graph edge has a source text."""
    info_dir = dest / "node_info"
    info_dir.mkdir(parents=True, exist_ok=True)
    errors = []
    retries = []
    # A long-lived ros2 daemon can serve a stale graph (nodes from earlier runs),
    # so every graph query discovers directly.
    direct = ["--no-daemon", "--spin-time", "3"]

    def run(cmd, out, attempts=3):
        for attempt in range(1, attempts + 1):
            try:
                # Lowest CPU priority: on a 4-core VM the CLI probes otherwise
                # starve AMCL/TF and Nav2 aborts the goal (E3 run_02 failure).
                done = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                                      preexec_fn=lambda: os.nice(19))
            except subprocess.TimeoutExpired:
                done = None
            if done is not None and done.returncode == 0:
                out.write_text(done.stdout)
                if attempt > 1:
                    retries.append({"argv": cmd, "attempts": attempt})
                return done.stdout
            time.sleep(1)
        errors.append({"argv": cmd, "error": "timeout" if done is None else done.stderr.strip(),
                       "attempts": attempts})
        return ""

    started_at, started = stamp(), time.monotonic()
    nodes = [line.strip() for line in run(["ros2", "node", "list", *direct], dest / "node_list.txt").splitlines()
             if line.strip()]
    # First line of `ros2 node info` is the node name; collect_from_dir trusts it.
    with ThreadPoolExecutor(max_workers=CLI_WORKERS) as pool:
        list(pool.map(lambda node: run(["ros2", "node", "info", node, *direct],
                                       info_dir / (node.strip("/").replace("/", "__") + ".txt")),
                      nodes))
    run(["ros2", "topic", "list", "-t", *direct], dest / "topic_list.txt")
    run(["ros2", "service", "list", "-t", *direct], dest / "service_list.txt")
    run(["ros2", "action", "list", "-t"], dest / "action_list.txt")
    run(["ros2", "topic", "info", "-v", "/cmd_vel", *direct], dest / "cmd_vel_info.txt")
    run(["ros2", "topic", "info", "-v", "/cmd_vel_nav", *direct], dest / "cmd_vel_nav_info.txt")
    for required in PARAM_DUMP_NODES:
        if required not in nodes:
            errors.append({"error": f"required node {required} not discovered"})
            continue
        # Live parameter values held by the node (not just the file it was given).
        param_dir = dest / "params"
        param_dir.mkdir(exist_ok=True)
        run(["ros2", "param", "dump", required, *direct],
            param_dir / (required.strip("/").replace("/", "__") + ".yaml"))
    meta = {"started_at": started_at, "finished_at": stamp(),
            "started_monotonic": started, "finished_monotonic": time.monotonic(),
            "node_count": len(nodes), "errors": errors, "retries": retries}
    write(dest / "capture_meta.json", meta)
    return meta


def capture_crg_runtime_graph(run_dir: Path, coverage: str,
                              scope: dict | None = None, raw_dir: Path | None = None,
                              output_name: str = "runtime_graph.json",
                              phase: str | None = None) -> Path:
    """Capture the live ROS graph in the exact Stage 5 input format.

    With ``raw_dir`` the raw CLI text is saved first and the graph is parsed
    from those saved files, so graph edges and raw evidence cannot diverge.
    """
    from ros2_sbom.collectors.runtime_graph_collector import collect_from_dir, collect_live

    package_map = json.loads(
        (ROOT / "config/nav2_node_package_map.json").read_text(encoding="utf-8")
    )
    meta = None
    if raw_dir is not None:
        meta = dump_ros_cli(raw_dir)
        if meta["errors"]:
            raise RuntimeError(f"ros2 CLI capture failed: {meta['errors'][:3]}")
        graph = collect_from_dir(raw_dir / "node_info", package_map=package_map, filter_infra=True)
    else:
        graph = collect_live(package_map=package_map, filter_infra=True)
    graph["source"] = "week5_live_ros_graph"
    graph["capture"] = {
        "coverage": coverage,
        "launch_profile": "tb3_simulation_launch",
        "missing_components": [],
    }
    if scope:
        graph["capture"]["scope"] = scope
    if phase:
        graph["capture"]["phase"] = phase
    if meta is not None:
        graph["capture"].update(raw_dir=str(raw_dir.relative_to(run_dir)),
                                started_at=meta["started_at"], finished_at=meta["finished_at"])
    output = run_dir / "runtime" / output_name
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
    elif experiment == "E3":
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
    parser.add_argument("experiment", choices=["E1", "E2", "E3", "E4", "E5"])
    parser.add_argument("run", choices=[f"{n:02d}" for n in range(1, 10)])
    parser.add_argument("--seconds", type=float, default=90.0)
    parser.add_argument("--dependencies", type=Path, default=ROOT / "output/gazebo_demo_env")
    parser.add_argument("--domain-id", type=int, default=105)
    parser.add_argument("--gazebo-port", type=int, default=11405)
    parser.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT,
                        help="run folders go to <out-root>/<experiment>/run_<NN>")
    parser.add_argument("--driving-snapshot-delay", type=float, default=8.0,
                        help="seconds after the goal is sent before the driving graph snapshot")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="allow uncommitted collector code for a non-week5 --out-root run")
    args = parser.parse_args()
    if args.seconds < 30:
        parser.error("Capture must be at least 30 seconds")
    deps = args.dependencies.resolve(strict=True)
    out_root = args.out_root.resolve()
    run_dir = out_root / args.experiment / f"run_{args.run}"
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
    diff = difflib.unified_diff(
        baseline.read_text().splitlines(keepends=True), target.read_text().splitlines(keepends=True),
        fromfile=f"original/{baseline.name}", tofile=f"modified/{target.name}")
    (run_dir / "raw/mutation.diff").write_text("".join(diff))
    hashes = {"original": {"path": str(baseline), "sha256": pinned_sha},
              "modified": {"path": str(target), "sha256": observed_sha}}
    write(run_dir / "raw/hashes.json", hashes)
    expected = yaml.safe_load(params_file.read_text())["velocity_smoother"]["ros__parameters"]["max_velocity"]
    if expected[0] != EXPECTED_MAX[args.experiment]:
        raise ValueError("Prepared YAML does not match the frozen experiment condition")
    version = subprocess.check_output(
        ["dpkg-query", "-W", "-f=${Version}", "ros-humble-nav2-bringup"], text=True).strip()
    project_commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    dirty = [line[3:] for line in subprocess.check_output(
        ["git", "-C", str(ROOT), "status", "--porcelain", "--", *CODE_PATHS], text=True).splitlines()]
    if dirty and out_root != DEFAULT_OUT_ROOT.resolve() and not args.allow_dirty:
        raise RuntimeError(f"Collector code is not committed; record would cite the wrong commit: {dirty}")
    environment = capture_environment(env, args, project_commit, dirty)
    write(run_dir / "environment.json", environment)
    if out_root != DEFAULT_OUT_ROOT.resolve():
        write(out_root / "environment.json", environment)
    record = json.loads((ROOT / "experiments/week5/_templates/record_template.json").read_text())
    record.update(experiment_id=args.experiment, run_id=f"run_{args.run}", recorded_at=stamp(),
        recorder="세연 역할 자동 실행기", SWUBOM_commit=project_commit,
        target_commit=f"apt:ros-humble-nav2-bringup@{version}", nav2_package_version=version,
        target_file=str(target), baseline_sha256=pinned_sha, observed_sha256=observed_sha,
        finding_origin="REAL", crg_version_id="crg-v2", integrity_status="UNKNOWN",
        manual_reachability_gt=("NOT_APPLICABLE" if args.experiment in {"E1", "E4"} else
                                "NOT_REACHABLE" if args.experiment == "E5" else "REACHABLE"),
        crg_reachability="", gt_label="", runtime_effect_gt="", validity="INVALID",
        invalid_reason="run_incomplete", evidence_source="RUN_LOG", evidence_paths=[],
        navigation_result="NOT_APPLICABLE")
    record["notes"] = (
        "File owner nav2_bringup; changed SDF region is consumed by "
        "/turtlebot3_imu. CRG output and independent GT pending."
        if args.experiment == "E5"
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
        command = ["ros2", "launch", "nav2_bringup", "tb3_simulation_launch.py", "headless:=True",
                   "use_rviz:=False", "use_composition:=False", "use_sim_time:=True",
                   f"params_file:={params_file.resolve()}"]
        if args.experiment == "E5":
            command.append(f"robot_sdf:={target.resolve()}")
        write(run_dir / "raw/launch_command.json", {"argv": command,
              "environment": {key: env[key] for key in ["ROS_DOMAIN_ID", "ROS_LOCALHOST_ONLY", "GAZEBO_MASTER_URI", "GAZEBO_MODEL_PATH", "LD_LIBRARY_PATH"]}})
        with (run_dir / "raw/launch.log").open("w") as log:
            process = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        print(f"{args.experiment} run_{args.run}: waiting for Nav2 readiness", flush=True)
        observer = Observer()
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
        observed = observer.parameter("/velocity_smoother", "max_velocity")
        if observed != expected:
            raise RuntimeError(f"Applied max_velocity differs: {observed} != {expected}")
        runtime_bindings(run_dir / "runtime", process)
        processes = json.loads((run_dir / "runtime/live_processes.json").read_text())
        smoother = [p for p in processes if p["executable"].endswith("/nav2_velocity_smoother/velocity_smoother")]
        if len(smoother) != 1:
            raise RuntimeError("Cannot identify launched velocity_smoother process")
        params = []
        argv = smoother[0]["argv"]
        for index, arg in enumerate(argv[:-1]):
            if arg == "--params-file":
                source = Path(argv[index + 1])
                dest = run_dir / "runtime" / f"effective_params_{len(params):02d}.yaml"
                shutil.copyfile(source, dest)
                params.append({"runtime_path": str(source), "copy": dest.name, "sha256": sha(dest)})
        write(run_dir / "runtime/applied_config.json", {"expected_max_velocity": expected,
              "observed_max_velocity": observed, "parameter_files": params, "lifecycle": states,
              "target_sha256": observed_sha})
        if not params:
            raise RuntimeError("No effective parameter file in velocity_smoother process")
        if args.experiment != "E5":
            # Pre-navigation snapshot; the driving snapshot below becomes runtime_graph.json.
            capture_crg_runtime_graph(run_dir, "partial", raw_dir=run_dir / "runtime/raw/pre_nav",
                                      output_name="runtime_graph_pre_nav.json",
                                      phase="pre_navigation")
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
        observer.samples.clear()
        observer.odometry_samples.clear()
        navigation_start = stamp()
        observer.navigate(1.5, -0.5)
        nav_started = time.monotonic()
        end = nav_started + args.seconds
        # The driving snapshot runs ros2 CLI subprocesses in a thread so the
        # main loop keeps spinning and no /cmd_vel samples are dropped.
        driving = {}

        def driving_capture():
            try:
                driving["path"] = capture_crg_runtime_graph(
                    run_dir, "partial", raw_dir=run_dir / "runtime/raw/driving",
                    phase="driving")
            except BaseException as exc:  # surfaced after the loop
                driving["error"] = exc

        snapshot = None
        while time.monotonic() < end:
            if process.poll() is not None:
                raise RuntimeError("Launch exited during navigation")
            if (snapshot is None and args.experiment != "E5"
                    and time.monotonic() - nav_started >= args.driving_snapshot_delay):
                snapshot = threading.Thread(target=driving_capture, daemon=True)
                snapshot.start()
            observer.spin(0.1)
            observer.advance_navigation()
        if snapshot is not None:
            snapshot.join(timeout=120)
            if snapshot.is_alive():
                raise RuntimeError("Driving runtime graph snapshot did not finish")
            if "error" in driving:
                raise RuntimeError(f"Driving runtime graph snapshot failed: {driving['error']}")
            meta = json.loads((run_dir / "runtime/raw/driving/capture_meta.json").read_text())
            window = [s for s in observer.samples if s["topic"] == "/cmd_vel"
                      and meta["started_monotonic"] <= s["received_monotonic"] <= meta["finished_monotonic"]]
            write(run_dir / "runtime/driving_snapshot_window.json", {
                "started_at": meta["started_at"], "finished_at": meta["finished_at"],
                "seconds_after_goal_sent": meta["started_monotonic"] - nav_started,
                "cmd_vel_samples_during_capture": len(window),
                "nonzero_cmd_vel_samples_during_capture": sum(abs(s["linear_x"]) > 1e-6 for s in window),
                "robot_moving_during_capture": any(abs(s["linear_x"]) > 1e-6 for s in window)})
        samples = [s for s in observer.samples if s["topic"] == "/cmd_vel"]
        odom = observer.odometry_samples
        if not samples or len(odom) < 2:
            raise RuntimeError("No /cmd_vel traffic or insufficient /odom samples")
        linear = [s["linear_x"] for s in samples]
        positive = [max(0, x) for x in linear]
        from statistics import mean
        p95 = percentile95(positive)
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
            "cmd_vel_positive_linear_p95": p95, "odom_path_length_m": distance,
            "goals_accepted": len(observer.goal_events), "goals_succeeded": len(completions)})
        record.update(cmd_vel_mean=mean(linear), cmd_vel_p95=p95,
                      cmd_vel_angular_mean=mean(s["angular_z"] for s in samples),
                      odom_distance_m=distance, goal_time_s=goal_time,
                      navigation_result="SUCCESS" if completions else "TIMEOUT",
                      validity="VALID", invalid_reason="")
        print(f"{args.experiment} run_{args.run}: {len(samples)} /cmd_vel samples, positive p95={p95:.3f}", flush=True)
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
        # Restore the active target to the sealed original and record the hash.
        shutil.copyfile(baseline, target)
        hashes["restored"] = {"path": str(target), "sha256": compute_sha256(target),
                              "matches_original": compute_sha256(target) == pinned_sha}
        write(run_dir / "raw/hashes.json", hashes)
        record["recorded_at"] = stamp()
        record["notes"] += f" Capture elapsed {time.monotonic() - started:.1f}s."
        # Large raw evidence remains in the local ignored output until the shared
        # Windows folder is available. The archive and its hash are in record.json.
        if out_root == DEFAULT_OUT_ROOT.resolve():
            archive_dir = ROOT / "output/week5/evidence"
        else:  # never overwrite the frozen week5 archives
            try:
                archive_dir = ROOT / "output/evidence" / out_root.relative_to(ROOT)
            except ValueError:
                archive_dir = ROOT / "output/evidence" / out_root.name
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
        write_manifest(run_dir, baseline, target)
        sums = [f"{compute_sha256(p)}  {p.relative_to(run_dir).as_posix()}"
                for p in sorted(run_dir.rglob("*"))
                if p.is_file() and p.name != "SHA256SUMS.txt"]
        (run_dir / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n")


if __name__ == "__main__":
    main()
