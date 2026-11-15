#!/usr/bin/env python3
"""Week 6 세연 역할 S2 — E1~E5 런타임 통계 확정기.

6주차 세연 항목: "`/cmd_vel`, `/odom`, 목표 완료 시간의 원본 기반 통계 확정".

모든 지표를 `runtime/`의 **원시 표본에서 다시 계산**하고, 5주차에 저장해 둔
`navigation_summary.json` 요약값과 교차 확인한다. 요약값을 그대로 복사하지 않는다.

계산 항목
  /cmd_vel      : 표본 수, 양의 선속도 표본 수, 양의 linear.x p95 / 최대 / 평균,
                  |angular.z| p95
  /cmd_vel_nav  : 양의 linear.x p95  (스무더 이전 플래너 출력 — E2/E3 구분 근거)
  /odom         : 경로 길이 재계산 (연속 표본 간 유클리드 거리 합)
  목표 완료시간 : 첫 목표 완료 시간, 완료된 목표들의 평균, 수락·성공 수

출력
  <out-dir>/run_level_runtime_stats.csv       run 15줄
  <out-dir>/scenario_level_runtime_stats.csv  시나리오 5줄 (평균·표준편차·최소·최대)
  <out-dir>/runtime_stats.json                전체 수치 + 교차검증 + 원본 SHA-256

사용
  python3 tools_week6/finalize_runtime_stats.py \
      --week5-root experiments/week5 \
      --out-dir experiments/week6/seyeon/runtime_stats
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone, timedelta
from pathlib import Path

KST = timezone(timedelta(hours=9))

VALID_RUNS: list[tuple[str, str, str]] = [
    ("E1", "run_01", "normal"),
    ("E1", "run_02", "normal"),
    ("E1", "run_03", "normal"),
    ("E2", "run_01", "comment_only_change"),
    ("E2", "run_02", "comment_only_change"),
    ("E2", "run_03", "comment_only_change"),
    ("E3", "run_01", "control_speed_limit_change"),
    ("E3", "run_02", "control_speed_limit_change"),
    ("E3", "run_03", "control_speed_limit_change"),
    ("E4", "run_01", "restored_original"),
    ("E4", "run_02", "restored_original"),
    ("E4", "run_03", "restored_original"),
    ("E5", "run_02", "imu_related_change"),
    ("E5", "run_04", "imu_related_change"),
    ("E5", "run_05", "imu_related_change"),
]

# action_msgs/msg/GoalStatus
STATUS_SUCCEEDED = 4

SOURCE_FILES = (
    "runtime/traffic_samples.json",
    "runtime/odometry_samples.json",
    "runtime/navigation_goal_events_final.json",
    "runtime/navigation_summary.json",
    "runtime/applied_config.json",
)


@dataclass
class RunStats:
    scenario: str
    run: str
    intervention: str

    # /cmd_vel
    cmd_vel_samples: int | None = None
    cmd_vel_positive_samples: int | None = None
    cmd_vel_positive_p95: float | None = None
    cmd_vel_positive_max: float | None = None
    cmd_vel_positive_mean: float | None = None
    cmd_vel_abs_angular_p95: float | None = None

    # /cmd_vel_nav
    cmd_vel_nav_samples: int | None = None
    cmd_vel_nav_positive_p95: float | None = None

    # 적용 파라미터
    observed_max_velocity_x: float | None = None

    # /odom
    odom_samples: int | None = None
    odom_path_length_m: float | None = None

    # 목표
    goals_accepted: int | None = None
    goals_succeeded: int | None = None
    first_goal_time_s: float | None = None
    completed_goal_time_mean_s: float | None = None
    completed_goal_times_s: list[float] = field(default_factory=list)

    capture_seconds: float | None = None

    # 저장된 요약과의 교차 확인
    crosscheck: dict[str, object] = field(default_factory=dict)
    source_sha256: dict[str, str] = field(default_factory=dict)


def p95(values: list[float]) -> float | None:
    """nearest-rank p95 (5주차 수집기와 동일 방식)."""
    if not values:
        return None
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1)))))
    return ordered[idx]


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def collect_run(week5_root: Path, scenario: str, run: str, intervention: str) -> RunStats:
    run_dir = week5_root / scenario / run
    stats = RunStats(scenario=scenario, run=run, intervention=intervention)

    for relative in SOURCE_FILES:
        path = run_dir / relative
        if path.exists():
            stats.source_sha256[relative] = sha256_of(path)

    # --- /cmd_vel, /cmd_vel_nav ---
    traffic_path = run_dir / "runtime/traffic_samples.json"
    if traffic_path.exists():
        samples = load_json(traffic_path)
        cmd_vel = [s for s in samples if s.get("topic") == "/cmd_vel"]
        cmd_vel_nav = [s for s in samples if s.get("topic") == "/cmd_vel_nav"]
        positive = [float(s["linear_x"]) for s in cmd_vel if float(s.get("linear_x", 0.0)) > 0.0]
        positive_nav = [
            float(s["linear_x"]) for s in cmd_vel_nav if float(s.get("linear_x", 0.0)) > 0.0
        ]
        angular = [abs(float(s.get("angular_z", 0.0))) for s in cmd_vel]

        stats.cmd_vel_samples = len(cmd_vel)
        stats.cmd_vel_nav_samples = len(cmd_vel_nav)
        stats.cmd_vel_positive_samples = len(positive)
        stats.cmd_vel_positive_p95 = p95(positive)
        stats.cmd_vel_positive_max = max(positive) if positive else None
        stats.cmd_vel_positive_mean = (
            round(statistics.fmean(positive), 6) if positive else None
        )
        stats.cmd_vel_abs_angular_p95 = p95(angular)
        stats.cmd_vel_nav_positive_p95 = p95(positive_nav)

    # --- 적용 파라미터 ---
    applied_path = run_dir / "runtime/applied_config.json"
    if applied_path.exists():
        observed = load_json(applied_path).get("observed_max_velocity") or []
        if observed:
            stats.observed_max_velocity_x = float(observed[0])

    # --- /odom 경로 길이 재계산 ---
    odom_path = run_dir / "runtime/odometry_samples.json"
    if odom_path.exists():
        odom = load_json(odom_path)
        stats.odom_samples = len(odom)
        total = 0.0
        for previous, current in zip(odom, odom[1:]):
            total += math.hypot(
                float(current["x"]) - float(previous["x"]),
                float(current["y"]) - float(previous["y"]),
            )
        stats.odom_path_length_m = total

    # --- 목표 완료 시간 ---
    goals_path = run_dir / "runtime/navigation_goal_events_final.json"
    if goals_path.exists():
        goals = load_json(goals_path)
        accepted = [g for g in goals if g.get("accepted")]
        stats.goals_accepted = len(accepted)
        durations: list[float] = []
        succeeded = 0
        for goal in accepted:
            if goal.get("cancel_requested_by_capture"):
                continue
            if goal.get("finished_monotonic") is None:
                continue
            if goal.get("status") == STATUS_SUCCEEDED:
                succeeded += 1
            durations.append(
                round(float(goal["finished_monotonic"]) - float(goal["accepted_monotonic"]), 3)
            )
        stats.goals_succeeded = succeeded
        stats.completed_goal_times_s = durations
        if durations:
            stats.first_goal_time_s = durations[0]
            stats.completed_goal_time_mean_s = round(statistics.fmean(durations), 3)

    # --- 저장된 요약과 교차 확인 ---
    summary_path = run_dir / "runtime/navigation_summary.json"
    if summary_path.exists():
        summary = load_json(summary_path)
        stats.capture_seconds = summary.get("capture_seconds")
        checks: dict[str, object] = {}

        stored_p95 = summary.get("cmd_vel_positive_linear_p95")
        if stored_p95 is not None and stats.cmd_vel_positive_p95 is not None:
            checks["cmd_vel_positive_p95"] = {
                "stored": stored_p95,
                "recomputed": stats.cmd_vel_positive_p95,
                "match": abs(stored_p95 - stats.cmd_vel_positive_p95) <= 1e-9,
            }
        stored_odom = summary.get("odom_path_length_m")
        if stored_odom is not None and stats.odom_path_length_m is not None:
            checks["odom_path_length_m"] = {
                "stored": stored_odom,
                "recomputed": stats.odom_path_length_m,
                "abs_diff_m": abs(stored_odom - stats.odom_path_length_m),
                "match": abs(stored_odom - stats.odom_path_length_m) <= 1e-6,
            }
        stored_cmd = summary.get("cmd_vel_samples")
        if stored_cmd is not None and stats.cmd_vel_samples is not None:
            checks["cmd_vel_samples"] = {
                "stored": stored_cmd,
                "recomputed": stats.cmd_vel_samples,
                "match": stored_cmd == stats.cmd_vel_samples,
            }
        stored_goals = summary.get("goals_accepted")
        if stored_goals is not None and stats.goals_accepted is not None:
            checks["goals_accepted"] = {
                "stored": stored_goals,
                "recomputed": stats.goals_accepted,
                "match": stored_goals == stats.goals_accepted,
            }
        stats.crosscheck = checks

    return stats


def aggregate(values: list[float | None]) -> dict[str, float | None]:
    present = [v for v in values if v is not None]
    if not present:
        return {"n": 0, "mean": None, "stdev": None, "min": None, "max": None}
    return {
        "n": len(present),
        "mean": round(statistics.fmean(present), 6),
        "stdev": round(statistics.stdev(present), 6) if len(present) > 1 else 0.0,
        "min": round(min(present), 6),
        "max": round(max(present), 6),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--week5-root", default="experiments/week5", type=Path)
    parser.add_argument("--out-dir", default="experiments/week6/seyeon/runtime_stats", type=Path)
    args = parser.parse_args()

    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    runs = [collect_run(args.week5_root, s, r, i) for s, r, i in VALID_RUNS]

    # ---------- run 단위 CSV ----------
    run_csv = out_dir / "run_level_runtime_stats.csv"
    run_columns = [
        "scenario",
        "run",
        "intervention",
        "observed_max_velocity_x",
        "cmd_vel_samples",
        "cmd_vel_positive_samples",
        "cmd_vel_positive_p95",
        "cmd_vel_positive_max",
        "cmd_vel_positive_mean",
        "cmd_vel_abs_angular_p95",
        "cmd_vel_nav_samples",
        "cmd_vel_nav_positive_p95",
        "odom_samples",
        "odom_path_length_m",
        "goals_accepted",
        "goals_succeeded",
        "first_goal_time_s",
        "completed_goal_time_mean_s",
        "capture_seconds",
    ]
    with run_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(run_columns)
        for stats in runs:
            row = asdict(stats)
            writer.writerow(
                [
                    row[column] if row.get(column) is not None else ""
                    for column in run_columns
                ]
            )

    # ---------- 시나리오 단위 CSV ----------
    metrics = [
        ("cmd_vel_positive_p95", "cmd_vel_positive_p95"),
        ("cmd_vel_nav_positive_p95", "cmd_vel_nav_positive_p95"),
        ("odom_path_length_m", "odom_path_length_m"),
        ("first_goal_time_s", "first_goal_time_s"),
        ("completed_goal_time_mean_s", "completed_goal_time_mean_s"),
    ]
    scenario_rows: list[dict[str, object]] = []
    for scenario in ["E1", "E2", "E3", "E4", "E5"]:
        subset = [s for s in runs if s.scenario == scenario]
        row: dict[str, object] = {
            "scenario": scenario,
            "intervention": subset[0].intervention if subset else "",
            "valid_runs": len(subset),
            "runs": "|".join(s.run for s in subset),
        }
        for label, attribute in metrics:
            summary = aggregate([getattr(s, attribute) for s in subset])
            row[f"{label}_mean"] = summary["mean"]
            row[f"{label}_stdev"] = summary["stdev"]
            row[f"{label}_min"] = summary["min"]
            row[f"{label}_max"] = summary["max"]
        scenario_rows.append(row)

    scenario_csv = out_dir / "scenario_level_runtime_stats.csv"
    with scenario_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(scenario_rows[0].keys()))
        writer.writeheader()
        for row in scenario_rows:
            writer.writerow({k: ("" if v is None else v) for k, v in row.items()})

    # ---------- 교차 확인 집계 ----------
    checked = 0
    matched = 0
    failures: list[dict[str, object]] = []
    for stats in runs:
        for name, result in stats.crosscheck.items():
            checked += 1
            if result.get("match"):
                matched += 1
            else:
                failures.append(
                    {"scenario": stats.scenario, "run": stats.run, "metric": name, **result}
                )

    detail = {
        "generated_at": datetime.now(KST).isoformat(),
        "role": "세연",
        "week6_item": "S2 런타임 통계 확정 (/cmd_vel, /odom, 목표 완료 시간)",
        "method": "runtime/ 원시 표본에서 전부 재계산. navigation_summary.json 값은 교차 확인에만 사용",
        "p95_definition": "양의 linear.x 표본의 nearest-rank 95 퍼센타일",
        "odom_definition": "odometry_samples.json 연속 표본 간 유클리드 거리 합",
        "goal_time_definition": (
            "finished_monotonic - accepted_monotonic. "
            "관측 종료 시 수집기가 취소한 목표(cancel_requested_by_capture)는 제외"
        ),
        "valid_runs": len(runs),
        "crosscheck_against_stored_summary": {
            "checks": checked,
            "matched": matched,
            "failures": failures,
        },
        "scenario_level": scenario_rows,
        "run_level": [asdict(s) for s in runs],
    }
    detail_path = out_dir / "runtime_stats.json"
    detail_path.write_text(
        json.dumps(detail, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # ---------- 콘솔 출력 ----------
    print(f"run 단위    : {run_csv}")
    print(f"시나리오 단위: {scenario_csv}")
    print(f"상세        : {detail_path}")
    print()
    header = (
        f"{'run':<10} {'cmd_vel p95':>11} {'nav p95':>8} {'odom(m)':>8} "
        f"{'1st goal':>9} {'goal평균':>9} {'목표':>6}"
    )
    print(header)
    print("-" * len(header))
    for s in runs:
        print(
            f"{s.scenario+'/'+s.run:<10} "
            f"{(f'{s.cmd_vel_positive_p95:.3f}' if s.cmd_vel_positive_p95 is not None else '-'):>11} "
            f"{(f'{s.cmd_vel_nav_positive_p95:.3f}' if s.cmd_vel_nav_positive_p95 is not None else '-'):>8} "
            f"{(f'{s.odom_path_length_m:.3f}' if s.odom_path_length_m is not None else '-'):>8} "
            f"{(f'{s.first_goal_time_s:.2f}' if s.first_goal_time_s is not None else '-'):>9} "
            f"{(f'{s.completed_goal_time_mean_s:.2f}' if s.completed_goal_time_mean_s is not None else '-'):>9} "
            f"{str(s.goals_succeeded)+'/'+str(s.goals_accepted):>6}"
        )
    print()
    print(f"{'시나리오':<8} {'cmd_vel p95 평균±표준편차':<26} {'odom 평균±표준편차':<22} 1st goal 평균±표준편차")
    print("-" * 95)
    for row in scenario_rows:
        speed = "{:.3f} ± {:.3f}".format(
            row["cmd_vel_positive_p95_mean"], row["cmd_vel_positive_p95_stdev"]
        )
        odom = "{:.3f} ± {:.3f}".format(
            row["odom_path_length_m_mean"], row["odom_path_length_m_stdev"]
        )
        goal = "{:.2f} ± {:.2f}".format(
            row["first_goal_time_s_mean"], row["first_goal_time_s_stdev"]
        )
        print(f"{row['scenario']:<8} {speed:<26} {odom:<22} {goal}")
    print()
    print(f"저장 요약값과 교차 확인: {matched}/{checked} 일치")
    if failures:
        print("불일치 항목:")
        for failure in failures:
            print("  ", failure)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
