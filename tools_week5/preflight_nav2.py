#!/usr/bin/env python3
"""Verify the real Nav2 launch/parameter chain in an isolated local simulation.

No navigation goal is sent. This preparation run is not an E1-E5 replicate.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.capture_official_nav2 import isolated_env, runtime_bindings, sha, stamp, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--params-file", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--dependencies", type=Path, default=ROOT / "output/gazebo_demo_env")
    parser.add_argument("--domain-id", type=int, default=105)
    parser.add_argument("--gazebo-port", type=int, default=11405)
    args = parser.parse_args()
    args.params_file = args.params_file.resolve(strict=True)
    args.out = args.out.resolve()
    dependencies = args.dependencies.resolve(strict=True)
    env = isolated_env(SimpleNamespace(
        extra_apt_prefix=[dependencies / "diagnostic/opt/ros/humble"],
        turtlebot3_model_root=dependencies / "tb3/opt/ros/humble",
        domain_id=args.domain_id, gazebo_port=args.gazebo_port))
    env.update(PYTHONDONTWRITEBYTECODE="1", ROS_LOG_DIR=str(args.out / "raw/ros_logs"))
    if os.environ.get("SWUBOM_WEEK5_PREFLIGHT") != sha(__file__):
        env["SWUBOM_WEEK5_PREFLIGHT"] = sha(__file__)
        os.execve(sys.executable, [sys.executable, "-u", "-B", str(Path(__file__).resolve()), *sys.argv[1:]], env)
    import yaml
    from scripts.official_nav2_observer import Observer, seal
    expected = yaml.safe_load(args.params_file.read_text())["velocity_smoother"]["ros__parameters"]["max_velocity"]
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "raw").mkdir()
    process = observer = None
    result = {"purpose": "readiness_preflight_only", "counts_as_experiment_run": False,
              "started_at": stamp(), "status": "incomplete", "target_file": str(args.params_file),
              "target_sha256": sha(args.params_file), "expected_max_velocity": expected,
              "project_commit": subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
              "script_sha256": sha(__file__)}
    try:
        with socket.socket() as check:
            check.bind(("127.0.0.1", args.gazebo_port))
        command = ["ros2", "launch", "nav2_bringup", "tb3_simulation_launch.py", "headless:=True",
                   "use_rviz:=False", "use_composition:=False", "use_sim_time:=True",
                   f"params_file:={args.params_file}"]
        write(args.out / "launch_command.json", {"argv": command,
              "environment": {key: env[key] for key in ["ROS_DOMAIN_ID", "ROS_LOCALHOST_ONLY", "GAZEBO_MASTER_URI", "GAZEBO_MODEL_PATH", "LD_LIBRARY_PATH"]}})
        with (args.out / "raw/launch.log").open("w") as log:
            process = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        print("Launch started; waiting for clock, odometry, and AMCL", flush=True)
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
        observer.spin(10)
        runtime_bindings(args.out, process)
        processes = json.loads((args.out / "live_processes.json").read_text())
        smoother = [p for p in processes if p["executable"].endswith("/nav2_velocity_smoother/velocity_smoother")]
        if len(smoother) != 1:
            raise RuntimeError("Cannot unambiguously identify the launched velocity_smoother process")
        params = []
        argv = smoother[0]["argv"]
        for index, arg in enumerate(argv[:-1]):
            if arg == "--params-file":
                source = Path(argv[index + 1])
                dest = args.out / f"effective_params_{len(params):02d}.yaml"
                shutil.copyfile(source, dest)
                params.append({"runtime_path": str(source), "copy": dest.name, "sha256": sha(dest)})
        if not params:
            raise RuntimeError("No effective parameter file found in the process arguments")
        for node in ["/velocity_smoother", "/controller_server"]:
            done = subprocess.run(["ros2", "node", "info", node, "--no-daemon", "--spin-time", "2"],
                                  env=env, capture_output=True, text=True, timeout=20, check=True)
            (args.out / (node.strip("/") + "_node_info.txt")).write_text(done.stdout)
        write(args.out / "odometry_samples.json", observer.odometry_samples)
        write(args.out / "traffic_samples.json", observer.samples)
        write(args.out / "initial_pose.json", observer.initial_pose_records)
        result.update(status="pass", lifecycle=states, observed_max_velocity=observed,
                      observed_min_velocity=observer.parameter("/velocity_smoother", "min_velocity"),
                      parameter_files=params, odometry_samples=len(observer.odometry_samples),
                      clock_received=observer.clock is not None,
                      effective_controller_max_vel_x=observer.parameter("/controller_server", "FollowPath.max_vel_x"))
        print("Readiness passed: lifecycle 9/9, max_velocity=" + str(observed), flush=True)
    except BaseException as exc:
        result.update(status="failed", error_type=type(exc).__name__, error=str(exc))
        raise
    finally:
        if observer:
            try:
                observer.close()
            except Exception as exc:
                result["observer_close_error"] = str(exc)
        if process:
            for sig, timeout in [(signal.SIGINT, 20), (signal.SIGTERM, 10), (signal.SIGKILL, 5)]:
                # Clean only the process group created by this invocation.
                try:
                    os.killpg(process.pid, sig)
                except ProcessLookupError:
                    break
                try:
                    process.wait(timeout=timeout)
                    break
                except subprocess.TimeoutExpired:
                    continue
            result["launch_returncode"] = process.poll()
        result["finished_at"] = stamp()
        write(args.out / "summary.json", result)
        seal(args.out)


if __name__ == "__main__":
    main()
