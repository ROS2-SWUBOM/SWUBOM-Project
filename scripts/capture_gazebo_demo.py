#!/usr/bin/env python3
"""Capture an actual Gazebo GUI and live telemetry from a separate demo run.

Start the official apt simulation and Xvfb first, then attach with this script.
Demo screenshots/video never replace the sealed Week 3 quantitative evidence.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.capture_official_nav2 import isolated_env, sha, stamp, write


def panel(path):
    """Display values measured by the live ROS observer, without image overlays."""
    while True:
        try:
            data = json.loads(path.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            time.sleep(0.15)
            continue
        topic = data.get("latest_cmd_vel") or {}
        pose = data.get("pose") or {}
        counts = data.get("traffic_counts", {})
        text = [
            "TURTLEBOT3 + NAV2 | GAZEBO",
            "LIVE SIMULATION DEMO  2026-11-01",
            "=" * 41,
            "",
            "Official apt / ROS 2 Humble",
            "Gazebo 11 / TurtleBot3 Waffle",
            "ROS domain: 97  |  software rendering",
            "",
            "CONTROL COMMAND FLOW",
            "controller_server -> /cmd_vel_nav",
            "velocity_smoother -> /cmd_vel",
            "",
            "LIVE RECEIVED MESSAGES (THIS DEMO)",
            f"/cmd_vel_nav : {counts.get('/cmd_vel_nav', 0):6d}",
            f"/cmd_vel     : {counts.get('/cmd_vel', 0):6d}",
            f"nonzero     : {data.get('nonzero_cmd_vel', 0):6d}",
            "",
            "LATEST /cmd_vel (geometry_msgs/Twist)",
            f"linear.x    : {topic.get('linear_x', 0):+8.3f} m/s",
            f"angular.z   : {topic.get('angular_z', 0):+8.3f} rad/s",
            "",
            "SIMULATED ROBOT ODOMETRY",
            f"x = {pose.get('x', 0):+7.3f} m",
            f"y = {pose.get('y', 0):+7.3f} m",
            f"displacement: {data.get('displacement', 0):6.3f} m",
            "",
            "NAVIGATE_TO_POSE ACTION",
            f"accepted goals: {data.get('accepted_goals', 0)}",
            f"completed goals: {data.get('succeeded_goals', 0)}",
            f"elapsed: {data.get('elapsed', 0):6.1f} s (wall)",
            "",
            "=" * 41,
            "Presentation demo only.",
            "Paper / baseline numbers remain frozen",
            "at the sealed 2026-10-16 run09 capture.",
            "",
            data.get("updated_at", "")[:32],
        ]
        print("\033[H\033[2J" + "\n".join(text), flush=True)
        time.sleep(0.15)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--display", default=":97")
    parser.add_argument("--seconds", type=float, default=35)
    args = parser.parse_args()
    if args.panel:
        panel(args.panel)
        return
    if not args.out:
        parser.error("--out is required when attaching to the simulator")
    dependencies = ROOT / "output/gazebo_demo_env"
    env = isolated_env(SimpleNamespace(extra_apt_prefix=[dependencies / "diagnostic/opt/ros/humble"],
        turtlebot3_model_root=dependencies / "tb3/opt/ros/humble", domain_id=97, gazebo_port=11397))
    env.update(DISPLAY=args.display, LIBGL_ALWAYS_SOFTWARE="1", QT_X11_NO_MITSHM="1",
               PYTHONDONTWRITEBYTECODE="1")
    if os.environ.get("SWUBOM_GUI_DEMO_ENV") != sha(__file__):
        env["SWUBOM_GUI_DEMO_ENV"] = sha(__file__)
        os.execve(sys.executable, [sys.executable, "-u", "-B", str(Path(__file__).resolve()), *sys.argv[1:]], env)
    from scripts.official_nav2_observer import Observer, seal
    from PIL import ImageGrab
    import cv2
    import numpy as np

    out = args.out.resolve()
    if out.is_relative_to(ROOT / "evidence/nav2_official_apt"):
        parser.error("Demo outputs must not be inside sealed official captures")
    out.mkdir(parents=True, exist_ok=False)
    started = stamp()
    observer = Observer()
    observer_closed = False
    terminal = None
    video = None
    shots = []
    frames = []
    try:
        print("Initializing AMCL from simulation clock and odometry", flush=True)
        observer.initialize()
        deadline = time.monotonic() + 45
        lifecycle = observer.lifecycle()
        while any(state["id"] != 3 for state in lifecycle.values()) and time.monotonic() < deadline:
            observer.spin(0.5)
            lifecycle = observer.lifecycle()
        if any(state["id"] != 3 for state in lifecycle.values()):
            raise RuntimeError(f"Lifecycle not ready: {lifecycle}")
        print("All 9 lifecycle nodes active; attaching live telemetry window", flush=True)
        tools = dependencies / "tools/usr/bin"
        tool_env = dict(env, LD_LIBRARY_PATH=str(dependencies / "tools/usr/lib/x86_64-linux-gnu") + ":" + env["LD_LIBRARY_PATH"])
        def xdo(*command):
            return subprocess.check_output([str(tools / "xdotool"), *map(str, command)], env=tool_env, text=True, timeout=10).strip()
        gazebo = xdo("search", "--onlyvisible", "--name", "^Gazebo$").splitlines()[0]
        xdo("windowmove", gazebo, 0, 0)
        xdo("windowsize", gazebo, 1150, 1000)
        state_path = out / "live_state.json"
        write(state_path, {})
        terminal = subprocess.Popen([str(tools / "xterm"), "-title", "SWUBOM live ROS telemetry",
            "-geometry", "49x55+1150+0", "-fa", "DejaVu Sans Mono", "-fs", "10.5",
            "-bg", "#101827", "-fg", "#c9f5e6", "-e", sys.executable, "-u", "-B", str(Path(__file__)),
            "--panel", str(state_path)], env=tool_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        observer.spin(1)
        window = xdo("search", "--onlyvisible", "--name", "^SWUBOM live ROS telemetry$").splitlines()[0]
        xdo("windowmove", window, 1150, 0)
        xdo("windowsize", window, 450, 1000)
        xdo("windowraise", window)
        observer.navigate(1.5, -0.5)
        print("Goal accepted; recording actual display at 5 fps", flush=True)
        video = cv2.VideoWriter(str(out / "gazebo_navigation_live.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 5, (1600, 1000))
        if not video.isOpened():
            raise RuntimeError("MP4 encoder unavailable")
        start = time.monotonic()
        next_frame = start
        last_state = 0
        while time.monotonic() - start < args.seconds:
            observer.spin(0.04)
            observer.advance_navigation()
            elapsed = time.monotonic() - start
            if elapsed - last_state >= 0.15:
                samples = [sample for sample in observer.samples if sample["topic"] == "/cmd_vel"]
                pose = observer.odometry_samples[-1]
                origin = observer.odometry_samples[0]
                state = {"updated_at": stamp(), "elapsed": elapsed,
                    "traffic_counts": dict(Counter(sample["topic"] for sample in observer.samples)),
                    "nonzero_cmd_vel": sum(abs(sample["linear_x"]) + abs(sample["angular_z"]) > 1e-6 for sample in samples),
                    "latest_cmd_vel": samples[-1] if samples else None, "pose": pose,
                    "displacement": math.hypot(pose["x"] - origin["x"], pose["y"] - origin["y"]),
                    "accepted_goals": sum(goal.get("accepted", False) for goal in observer.goal_events),
                    "succeeded_goals": sum(goal.get("status") == 4 for goal in observer.goal_events)}
                write(state_path, state)
                last_state = elapsed
            if time.monotonic() >= next_frame:
                screen = ImageGrab.grab(xdisplay=args.display)
                video.write(cv2.cvtColor(np.asarray(screen), cv2.COLOR_RGB2BGR))
                frames.append({"captured_at": stamp(), "elapsed_wall_seconds": elapsed})
                next_frame += 0.2
                if len(shots) < 2 and elapsed >= (7, 22)[len(shots)] and state["nonzero_cmd_vel"]:
                    path = out / f"gazebo_navigation_{len(shots) + 1:02d}.png"
                    screen.save(path)
                    shots.append({"path": path.name, "captured_at": stamp(), "live_state": state})
                    print("Captured " + path.name, flush=True)
        if len(shots) != 2 or state["nonzero_cmd_vel"] == 0 or max(
                math.hypot(p["x"] - observer.odometry_samples[0]["x"], p["y"] - observer.odometry_samples[0]["y"])
                for p in observer.odometry_samples) < 0.2:
            raise RuntimeError("Demo did not demonstrate motion with two screenshots")
        video.release()
        video = None
        observer.close()
        observer_closed = True
        write(out / "traffic_samples.json", observer.samples)
        write(out / "odometry_samples.json", observer.odometry_samples)
        write(out / "goal_events.json", observer.goal_events)
        write(out / "video_frames.json", frames)
        summary = {"status": "captured", "purpose": "presentation_demo_only", "started_at": started,
            "finished_at": stamp(), "baseline_capture_unchanged": "2026-10-16_run09",
            "display": args.display, "resolution": [1600, 1000], "domain_id": 97, "gazebo_port": 11397,
            "software_rendering": True, "screen_capture": "PIL.ImageGrab of the actual X11 display; no compositing",
            "telemetry_panel": "live_state.json measured by the ROS observer, displayed in a real xterm window",
            "lifecycle": lifecycle, "screenshots": shots, "video": {"path": "gazebo_navigation_live.mp4",
            "fps": 5, "frames": len(frames), "duration_seconds": len(frames) / 5},
            "last_live_state": state, "goals": observer.goal_events,
            "environment": {key: env[key] for key in ("AMENT_PREFIX_PATH", "ROS_DOMAIN_ID", "GAZEBO_MASTER_URI", "GAZEBO_MODEL_PATH", "LD_LIBRARY_PATH")},
            "apt_archives": [{"path": path.name, "sha256": sha(path)} for path in sorted((dependencies / "archives").glob("*.deb"))]}
        write(out / "summary.json", summary)
        seal(out)
        print(json.dumps({"status": "captured", "screenshots": 2, "video_frames": len(frames), "live": state}, indent=2), flush=True)
    except BaseException as exc:
        write(out / "failure.json", {"at": stamp(), "error": str(exc)})
        raise
    finally:
        if not observer_closed:
            try:
                observer.close()
            except Exception as cleanup_error:
                write(out / "cleanup_error.json", {"error": str(cleanup_error)})
        if video:
            video.release()
        if terminal:
            terminal.terminate()
            terminal.wait(timeout=5)


if __name__ == "__main__":
    main()
