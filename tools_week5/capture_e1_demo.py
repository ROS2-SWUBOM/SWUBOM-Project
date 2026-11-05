#!/usr/bin/env python3
"""Capture two actual Gazebo GUI frames during an E1-condition presentation run.

This visual run is separate from the three quantitative E1 replicates.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.capture_official_nav2 import isolated_env, sha, stamp, write


def stop_group(process):
    if process is None:
        return
    for sig, timeout in ((signal.SIGINT, 20), (signal.SIGTERM, 10), (signal.SIGKILL, 5)):
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=timeout)
            return
        except subprocess.TimeoutExpired:
            continue


def main():
    deps = ROOT / "output/gazebo_demo_env"
    original = ROOT / "experiments/week5/_sealed/E1_original/nav2_params.yaml"
    params = ROOT / "output/week5/active/nav2_params.yaml"
    out = ROOT / "output/week5/evidence/e1_gui_demo_run01"
    tracked = ROOT / "experiments/week5/_integrated/e1_gui_demo"
    if out.exists() or tracked.exists():
        raise FileExistsError("Visual demo output already exists; refusing overwrite")
    if sha(original) != sha(params):
        raise ValueError("Active E1 demo YAML is not the sealed original")
    env = isolated_env(SimpleNamespace(extra_apt_prefix=[deps / "diagnostic/opt/ros/humble"],
        turtlebot3_model_root=deps / "tb3/opt/ros/humble", domain_id=107, gazebo_port=11407))
    env.update(DISPLAY=":98", LIBGL_ALWAYS_SOFTWARE="1", QT_X11_NO_MITSHM="1",
               PYTHONDONTWRITEBYTECODE="1", ROS_LOG_DIR=str(out / "ros_logs"))
    if os.environ.get("SWUBOM_WEEK5_GUI_DEMO") != sha(__file__):
        env["SWUBOM_WEEK5_GUI_DEMO"] = sha(__file__)
        os.execve(sys.executable, [sys.executable, "-u", "-B", str(Path(__file__).resolve())], env)
    from PIL import ImageGrab
    from scripts.official_nav2_observer import Observer

    out.mkdir(parents=True)
    result = {"purpose": "E1-condition visual demo; not an E1 replicate",
              "started_at": stamp(), "status": "incomplete", "params_file": str(params),
              "params_sha256": sha(params), "ros_domain_id": 107, "gazebo_port": 11407,
              "display": ":98", "rendering": "Mesa software", "screenshots": []}
    xvfb = launch = observer = None
    try:
        with (out / "xvfb.log").open("w") as log:
            xvfb = subprocess.Popen([str(deps / "tools/usr/bin/Xvfb"), ":98", "-screen", "0",
                                     "1600x1000x24", "-ac", "-nolisten", "tcp"],
                                    env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        deadline = time.monotonic() + 15
        while not Path("/tmp/.X11-unix/X98").exists() and time.monotonic() < deadline:
            if xvfb.poll() is not None:
                raise RuntimeError("Xvfb exited before display became available")
            time.sleep(0.1)
        if not Path("/tmp/.X11-unix/X98").exists():
            raise RuntimeError("Xvfb display :98 unavailable")
        command = ["ros2", "launch", "nav2_bringup", "tb3_simulation_launch.py",
                   "headless:=False", "use_rviz:=False", "use_composition:=False",
                   "use_sim_time:=True", f"params_file:={params}"]
        write(out / "launch_command.json", {"argv": command, "display": ":98"})
        with (out / "launch.log").open("w") as log:
            launch = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT,
                                      start_new_session=True)
        observer = Observer()
        observer.initialize()
        deadline = time.monotonic() + 60
        states = observer.lifecycle()
        while any(value["id"] != 3 for value in states.values()) and time.monotonic() < deadline:
            observer.spin(1)
            states = observer.lifecycle()
        if any(value["id"] != 3 for value in states.values()):
            raise RuntimeError(f"Nav2 lifecycle not active: {states}")
        observed = observer.parameter("/velocity_smoother", "max_velocity")
        if observed != [0.26, 0.0, 1.0]:
            raise RuntimeError(f"E1 parameter mismatch: {observed}")
        tool_env = dict(env, LD_LIBRARY_PATH=str(deps / "tools/usr/lib/x86_64-linux-gnu") + ":" + env["LD_LIBRARY_PATH"])
        xdotool = str(deps / "tools/usr/bin/xdotool")
        deadline = time.monotonic() + 30
        window = None
        while window is None and time.monotonic() < deadline:
            found = subprocess.run([xdotool, "search", "--onlyvisible", "--name", "^Gazebo$"],
                                   env=tool_env, capture_output=True, text=True)
            if found.returncode == 0 and found.stdout.strip():
                window = found.stdout.splitlines()[0]
            else:
                time.sleep(0.5)
        if window is None:
            raise RuntimeError("Gazebo GUI window not visible")
        for command in (("windowmove", window, "0", "0"), ("windowsize", window, "1600", "1000"),
                        ("windowraise", window)):
            subprocess.run([xdotool, *command], env=tool_env, check=True, capture_output=True)
        observer.samples.clear()
        observer.odometry_samples.clear()
        observer.navigate(1.5, -0.5)
        start = time.monotonic()
        for index, threshold in enumerate((7, 22), start=1):
            while time.monotonic() - start < threshold:
                if launch.poll() is not None:
                    raise RuntimeError("Gazebo launch exited during screenshot capture")
                observer.spin(0.1)
                observer.advance_navigation()
            image = ImageGrab.grab(xdisplay=":98")
            if image.size != (1600, 1000):
                raise RuntimeError(f"Unexpected screenshot size: {image.size}")
            path = out / f"gazebo_e1_{index:02d}.png"
            image.save(path)
            traffic = [s for s in observer.samples if s["topic"] == "/cmd_vel"]
            pose = observer.odometry_samples[-1]
            result["screenshots"].append({"file": path.name, "sha256": sha(path),
                  "captured_at": stamp(), "cmd_vel_samples": len(traffic),
                  "nonzero_cmd_vel_samples": sum(abs(s["linear_x"]) + abs(s["angular_z"]) > 1e-6
                                                   for s in traffic),
                  "pose_x": pose["x"], "pose_y": pose["y"]})
            print(f"Captured {path.name}: {len(traffic)} /cmd_vel samples", flush=True)
        a, b = result["screenshots"]
        if not a["nonzero_cmd_vel_samples"] or not b["nonzero_cmd_vel_samples"]:
            raise RuntimeError("No nonzero control traffic during demo")
        if math.hypot(b["pose_x"] - a["pose_x"], b["pose_y"] - a["pose_y"]) < 0.2:
            raise RuntimeError("Two screenshots do not demonstrate robot movement")
        result.update(status="captured", observed_max_velocity=observed, lifecycle=states,
                      motion_between_screenshots_m=math.hypot(b["pose_x"] - a["pose_x"],
                                                             b["pose_y"] - a["pose_y"]))
        tracked.mkdir(parents=True)
        for shot in result["screenshots"]:
            shutil.copyfile(out / shot["file"], tracked / shot["file"])
    except BaseException as exc:
        result.update(status="failed", error_type=type(exc).__name__, error=str(exc))
        raise
    finally:
        if observer:
            try:
                observer.close()
            except Exception as exc:
                result["observer_close_error"] = str(exc)
        stop_group(launch)
        stop_group(xvfb)
        result["finished_at"] = stamp()
        write(out / "summary.json", result)
        if result["status"] == "captured":
            write(tracked / "summary.json", result)


if __name__ == "__main__":
    main()
