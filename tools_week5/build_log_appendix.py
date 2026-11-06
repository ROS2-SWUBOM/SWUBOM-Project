#!/usr/bin/env python3
"""Embed unedited Week 5 evidence files in a reviewable Markdown appendix."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments/week5"
RUNS = {"E1": ("01", "02", "03"), "E2": ("01", "02", "03"),
        "E3": ("01", "02", "03"), "E4": ("01", "02", "03"),
        "E5": ("02", "04", "05")}
TARGET = EXP / "SEYEON_LOG_APPENDIX.md"


def link(path: Path) -> str:
    return path.relative_to(EXP).as_posix()


def embed(lines: list[str], path: Path) -> None:
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    lines.append(f"#### [`{link(path)}`]({link(path)})\n")
    lines.append(f"SHA-256: `{digest}`\n")
    if not data:
        lines.append("원본 파일은 0바이트다. 봉인본과 관측본 사이에 diff가 없음을 뜻한다.\n")
        return
    if not data.endswith(b"\n") or b"```" in data:
        raise ValueError(f"Cannot embed without changing bytes: {path}")
    content = data.decode("utf-8")
    language = "diff" if path.suffix == ".patch" else ("text" if path.suffix == ".txt" else "json")
    lines.append(f"```{language}\n{content}```\n")


def main() -> None:
    lines = [
        "# 세연 E1~E5 원문 로그 부록\n",
        "이 부록의 코드 블록은 링크된 증거 파일 내용을 그대로 포함한다. 각 SHA-256은 코드 블록에 대응하는 원본 파일의 해시다. 요약과 판정은 [세연 결과 문서](SEYEON_RESULT.md)에 있다.\n",
        "`raw/launch.log`, `raw/ros_logs/`, `runtime/traffic_samples.json`, `runtime/odometry_samples.json`은 각 실행 아래 원본 링크로 제공한다. 이 파일들은 길어서 본문에 중복 삽입하지 않았다.\n",
        "E5 `run_01`, `run_03`은 무효 시도이므로 유효 n=3의 로그 부록에서 제외했다. 원본 무효 기록은 해당 실행 폴더에 보존돼 있다.\n",
        "## 실행별 상세 값\n",
    ]
    table = [
        "| 실행 | 무결성 | Stage 4 finding | 적용 선속도 상한 (m/s) | `/cmd_vel` p95 (m/s) | `/odom` 경로 (m) | 목표 성공 | 세연 측 GT |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for experiment, ids in RUNS.items():
        for run in ids:
            folder = EXP / experiment / f"run_{run}"
            record = json.loads((folder / "record.json").read_text())
            applied = json.loads((folder / "runtime/applied_config.json").read_text())
            navigation = json.loads((folder / "runtime/navigation_summary.json").read_text())
            scan = json.loads((folder / "integrity/scan_run/summary.json").read_text())
            table.append(
                f"| [{experiment} run_{run}]({link(folder / 'record.json')}) | {record['integrity_status']} | "
                f"{', '.join(scan['finding_ids']) or '없음'} | "
                f"{applied['observed_max_velocity'][0]:.3f} | {navigation['cmd_vel_positive_linear_p95']:.3f} | "
                f"{navigation['odom_path_length_m']:.3f} | {navigation['goals_succeeded']} | {record['gt_label']} |"
            )
    lines.append("\n".join(table) + "\n")
    count = 0
    for experiment, ids in RUNS.items():
        lines.append(f"## {experiment}\n")
        for run in ids:
            folder = EXP / experiment / f"run_{run}"
            record = json.loads((folder / "record.json").read_text())
            if record["validity"] != "VALID":
                raise ValueError(f"Expected valid run: {folder}")
            lines.append(f"### {experiment} run_{run} 원본 파일\n")
            lines.append(" · ".join(
                f"[{label}]({link(folder / relative)})" for label, relative in (
                    ("실행 기록", "record.json"),
                    ("ROS launch 전체 로그", "raw/launch.log"),
                    ("노드별 ROS 로그", "raw/ros_logs/"),
                    ("/cmd_vel 전체 표본", "runtime/traffic_samples.json"),
                    ("/odom 전체 표본", "runtime/odometry_samples.json"),
                    ("목표 이벤트", "runtime/navigation_goal_events_final.json"),
                    ("세연 측 GT", "gt/seyeon_gt.json"),
                )) + "\n")
            paths = [
                folder / "integrity/scan_run/summary.json",
                folder / "integrity/scan_run/stage4_findings.json",
                folder / "runtime/applied_config.json",
                folder / "runtime/navigation_summary.json",
                folder / "gt/original_vs_observed.patch",
            ]
            if experiment == "E5":
                paths.append(folder / "runtime/imu_idle_summary.json")
                graph = folder / "runtime/imu_graph.json"
                paths.append(graph if graph.exists() else folder / "runtime/imu_topic_info.txt")
            for path in paths:
                embed(lines, path)
            count += 1
    TARGET.write_text("\n".join(lines), encoding="utf-8")
    print(f"Embedded source logs for {count} valid runs: {TARGET}")


if __name__ == "__main__":
    main()
