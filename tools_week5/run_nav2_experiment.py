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
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ros2_sbom.collectors.hash_collector import compute_sha256
from scripts.capture_official_nav2 import isolated_env, runtime_bindings, sha, stamp, write
from tools_week5.scan_integrity import scan

BASELINE = ROOT / "experiments/week5/_sealed/E1_original/nav2_params.yaml"
PINNED_SHA256 = "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380"
EXPECTED_MAX = {"E1": 0.26, "E2": 0.26, "E3": 0.078, "E4": 0.26}


def percentile95(values):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * 0.95) - 1)]


def path_length(points):
    return sum(math.hypot(b["x"] - a["x"], b["y"] - a["y"])
               for a, b in zip(points, points[1:]))


def prepare_target(experiment, target):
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
    parser.add_argument("experiment", choices=["E1", "E2", "E3", "E4"])
    parser.add_argument("run", choices=["01", "02", "03"])
    parser.add_argument("--seconds", type=float, default=90.0)
    parser.add_argument("--dependencies", type=Path, default=ROOT / "output/gazebo_demo_env")
    parser.add_argument("--domain-id", type=int, default=105)
    parser.add_argument("--gazebo-port", type=int, default=11405)
    args = parser.parse_args()
    if args.seconds < 30:
        parser.error("Capture must be at least 30 seconds")
    deps = args.dependencies.resolve(strict=True)
    run_dir = ROOT / "experiments/week5" / args.experiment / f"run_{args.run}"
    target = ROOT / "output/week5/active/nav2_params.yaml"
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
    observed_sha = prepare_target(args.experiment, target)
    shutil.copyfile(target, run_dir / "raw/observed_nav2_params.yaml")
    expected = yaml.safe_load(target.read_text())["velocity_smoother"]["ros__parameters"]["max_velocity"]
    if expected[0] != EXPECTED_MAX[args.experiment]:
        raise ValueError("Prepared YAML does not match the frozen experiment condition")
    version = subprocess.check_output(
        ["dpkg-query", "-W", "-f=${Version}", "ros-humble-nav2-bringup"], text=True).strip()
    project_commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    record = json.loads((ROOT / "experiments/week5/_templates/record_template.json").read_text())
    record.update(experiment_id=args.experiment, run_id=f"run_{args.run}", recorded_at=stamp(),
        recorder="Codex (automated run for Seyeon role)", SWUBOM_commit=project_commit,
        target_commit=f"apt:ros-humble-nav2-bringup@{version}", nav2_package_version=version,
        target_file=str(target), baseline_sha256=PINNED_SHA256, observed_sha256=observed_sha,
        finding_origin="REAL", crg_version_id="crg-v2", integrity_status="UNKNOWN",
        manual_reachability_gt="NOT_APPLICABLE" if args.experiment in {"E1", "E4"} else "REACHABLE",
        crg_reachability="", gt_label="", runtime_effect_gt="", validity="INVALID",
        invalid_reason="run_incomplete", evidence_source="RUN_LOG", evidence_paths=[],
        navigation_result="NOT_APPLICABLE")
    record["notes"] = "File owner nav2_bringup; actual consumer /velocity_smoother. CRG output and independent GT pending."
    write(record_path, record)
    process = observer = None
    started = time.monotonic()
    try:
        with socket.socket() as check:
            check.bind(("127.0.0.1", args.gazebo_port))
        integrity = scan(target, BASELINE, PINNED_SHA256, "nav2_bringup", version,
                         run_dir / "integrity/scan_run")
        record["integrity_status"] = integrity["integrity_status"]
        record["finding_id"] = ",".join(integrity["finding_ids"])
        write(record_path, record)
        command = ["ros2", "launch", "nav2_bringup", "tb3_simulation_launch.py", "headless:=True",
                   "use_rviz:=False", "use_composition:=False", "use_sim_time:=True",
                   f"params_file:={target.resolve()}"]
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
        observer.samples.clear()
        observer.odometry_samples.clear()
        navigation_start = stamp()
        observer.navigate(1.5, -0.5)
        end = time.monotonic() + args.seconds
        while time.monotonic() < end:
            if process.poll() is not None:
                raise RuntimeError("Launch exited during navigation")
            observer.spin(0.1)
            observer.advance_navigation()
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
        record["recorded_at"] = stamp()
        record["notes"] += f" Capture elapsed {time.monotonic() - started:.1f}s."
        # Large raw evidence remains in the local ignored output until the shared
        # Windows folder is available. The archive and its hash are in record.json.
        archive_dir = ROOT / "output/week5/evidence"
        archive_dir.mkdir(parents=True, exist_ok=True)
        archive = archive_dir / f"{args.experiment}_run_{args.run}.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            for folder in ("raw", "runtime", "integrity"):
                tar.add(run_dir / folder, arcname=f"{args.experiment}_run_{args.run}/{folder}")
        record["evidence_paths"] = [str(archive), str(run_dir / "integrity/scan_run/stage4_findings.json"),
                                    str(run_dir / "runtime/navigation_summary.json")]
        record["notes"] += f" Local evidence archive SHA-256={compute_sha256(archive)}."
        write(record_path, record)


if __name__ == "__main__":
    main()
