#!/usr/bin/env python3
"""Record a real RViz screen capture of one Nav2 condition on a virtual display.

This is a screen recording of the actual RViz process (Xvfb + ffmpeg x11grab),
not an animation rebuilt from logs. Demo runs are separate from measurement runs.

  python3 tools_week7/record_demo.py E1 --seconds 70
  python3 tools_week7/record_demo.py E3 --seconds 70
The params file is a private copy; output/week5/active/nav2_params.yaml is untouched.
"""
from __future__ import annotations

import argparse, json, os, signal, subprocess, sys, time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.capture_official_nav2 import isolated_env, sha, stamp, write  # noqa: E402

SEALED = ROOT / "experiments/week5/_sealed/E1_original/nav2_params.yaml"
CHANGE = {"E1": None, "E3": (b"    max_velocity: [0.26, 0.0, 1.0]", b"    max_velocity: [0.078, 0.0, 1.0]")}
LABEL = {"E1": "E1 original  (velocity_smoother max_velocity 0.26 m/s)",
         "E3": "E3 tampered  (velocity_smoother max_velocity 0.078 m/s)"}
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("condition", choices=sorted(CHANGE))
    ap.add_argument("--seconds", type=float, default=70.0)
    ap.add_argument("--out-dir", type=Path, default=ROOT / "experiments/week7/seyeon/video")
    ap.add_argument("--display", default=":99")
    ap.add_argument("--size", default="1280x720")
    ap.add_argument("--dependencies", type=Path, default=ROOT / "output/gazebo_demo_env")
    a = ap.parse_args()
    deps = a.dependencies.resolve(strict=True)
    env = isolated_env(SimpleNamespace(extra_apt_prefix=[deps / "diagnostic/opt/ros/humble"],
                                       turtlebot3_model_root=deps / "tb3/opt/ros/humble",
                                       domain_id=107, gazebo_port=11407))
    env.update(PYTHONDONTWRITEBYTECODE="1", DISPLAY=a.display, LIBGL_ALWAYS_SOFTWARE="1",
               QT_QPA_PLATFORM="xcb")
    if os.environ.get("SWUBOM_DEMO_REC") != sha(__file__):
        env["SWUBOM_DEMO_REC"] = sha(__file__)
        os.execve(sys.executable, [sys.executable, "-u", "-B", str(Path(__file__).resolve()), *sys.argv[1:]], env)
    from scripts.official_nav2_observer import Observer

    out = a.out_dir / a.condition
    out.mkdir(parents=True, exist_ok=True)
    params = out / "nav2_params.yaml"
    data = SEALED.read_bytes()
    if CHANGE[a.condition]:
        before, after = CHANGE[a.condition]
        assert data.count(before) == 1
        data = data.replace(before, after)
    params.write_bytes(data)
    rviz_cfg = Path(__file__).resolve().parent / "demo_rviz.rviz"
    if not rviz_cfg.is_file():
        raise FileNotFoundError(rviz_cfg)

    procs = []
    def start(cmd, log, **kw):
        p = subprocess.Popen(cmd, env=env, stdout=open(out / log, "w"), stderr=subprocess.STDOUT,
                             start_new_session=True, **kw)
        procs.append(p); return p

    meta = {"condition": a.condition, "label": LABEL[a.condition], "params_sha256": sha(params),
            "started_at": stamp(), "display": a.display, "size": a.size,
            "capture": "real RViz window on Xvfb, recorded with ffmpeg x11grab",
            "not_a_measurement_run": True}
    video = out / f"{a.condition}_rviz.mp4"
    try:
        start(["Xvfb", a.display, "-screen", "0", f"{a.size}x24", "+extension", "GLX", "-nolisten", "tcp"], "xvfb.log")
        time.sleep(2)
        start(["ros2", "launch", "nav2_bringup", "tb3_simulation_launch.py", "headless:=True", "use_rviz:=True",
               "use_composition:=False", "use_sim_time:=True", f"params_file:={params}",
               f"rviz_config_file:={rviz_cfg}"], "launch.log")
        obs = Observer()
        obs.initialize()                       # waits for clock/odom, sets initial pose (-2.0, -0.5)
        deadline = time.monotonic() + 90
        while any(s["id"] != 3 for s in obs.lifecycle().values()) and time.monotonic() < deadline:
            obs.spin(1)
        meta["lifecycle_active"] = all(s["id"] == 3 for s in obs.lifecycle().values())
        meta["observed_max_velocity"] = obs.parameter("/velocity_smoother", "max_velocity")
        obs.spin(5)                            # let RViz finish drawing map/costmaps
        draw = (f"drawtext=fontfile={FONT}:text='{LABEL[a.condition]}':x=20:y=20:fontsize=26:"
                f"fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=8,"
                f"drawtext=fontfile={FONT}:text='t = %{{pts\\:hms}}':x=20:y=h-50:fontsize=26:"
                f"fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=8")
        rec = start(["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab", "-framerate", "15",
                     "-video_size", a.size, "-i", f"{a.display}.0", "-t", str(a.seconds),
                     "-vf", draw, "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                     str(video)], "ffmpeg.log")
        obs.samples.clear(); obs.odometry_samples.clear()
        obs.navigate(1.5, -0.5)                # same goal as the measurement runs
        end = time.monotonic() + a.seconds
        while time.monotonic() < end:
            obs.spin(0.1); obs.advance_navigation()
        rec.wait(timeout=60)
        cv = [s["linear_x"] for s in obs.samples if s["topic"] == "/cmd_vel" and s["linear_x"] > 0]
        cv.sort()
        meta["cmd_vel_positive_p95_during_video"] = cv[int(round(0.95 * (len(cv) - 1)))] if cv else None
        done = [e for e in obs.goal_events if e.get("status") == 4]
        meta["first_goal_time_s"] = (done[0]["finished_monotonic"] - done[0]["accepted_monotonic"]) if done else None
        obs.close()
    finally:
        for p in reversed(procs):
            for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(p.pid, sig); p.wait(timeout=15); break
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    continue
        meta["finished_at"] = stamp()
        meta["video"] = str(video.relative_to(ROOT)) if video.exists() else None
        meta["video_sha256"] = sha(video) if video.exists() else None
        write(out / "demo_meta.json", meta)
        print(json.dumps(meta, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
