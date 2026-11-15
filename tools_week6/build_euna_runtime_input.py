#!/usr/bin/env python3
"""Week 6 세연 역할 S3 — 은아의 런타임 신뢰도 R 계산용 입력 생성기.

은아가 쓰는 기존 산식과 컬럼명을 그대로 유지한다.

    runtime_impact_score = min(1, |speed_p95 - baseline_speed_p95| / baseline_speed_p95)

기존 `experiments/week6/euna/run_level_results/run_level_scores.csv`와 호환되도록
같은 컬럼을 먼저 배치하고, 세연 쪽에서 확정한 지표를 뒤에 덧붙인다.

추가 컬럼
  cmd_vel_nav_positive_p95   스무더 이전 플래너 출력. E2와 E3를 구분하는 유일한 속도 근거
  first_goal_time_s          첫 목표 완료 시간
  completed_goal_time_mean_s 완료된 목표들의 평균 시간
  goals_succeeded / goals_accepted
  observed_max_velocity_x    실제 /velocity_smoother에 적용된 상한
  traffic_samples_sha256     원본 표본 파일 해시 (재현 확인용)

사용
  python3 tools_week6/build_euna_runtime_input.py \
      --stats experiments/week6/seyeon/runtime_stats/runtime_stats.json \
      --out-dir experiments/week6/seyeon/for_euna
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

KST = timezone(timedelta(hours=9))

BASELINE_SCENARIO = "E1"


def runtime_impact_score(speed: float, baseline: float) -> float:
    """은아의 기존 산식 그대로."""
    if baseline == 0:
        return 0.0
    return min(1.0, abs(speed - baseline) / baseline)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stats",
        default="experiments/week6/seyeon/runtime_stats/runtime_stats.json",
        type=Path,
    )
    parser.add_argument("--out-dir", default="experiments/week6/seyeon/for_euna", type=Path)
    parser.add_argument(
        "--compare",
        default="experiments/week6/euna/run_level_results/run_level_scores.csv",
        type=Path,
        help="은아의 기존 run 단위 CSV. 있으면 값 일치 여부를 함께 보고한다.",
    )
    args = parser.parse_args()

    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    detail = json.loads(args.stats.read_text(encoding="utf-8"))
    runs = detail["run_level"]

    # 기준값 두 가지
    e1_runs = {r["run"]: r for r in runs if r["scenario"] == BASELINE_SCENARIO}
    e1_values = [
        r["cmd_vel_positive_p95"]
        for r in e1_runs.values()
        if r["cmd_vel_positive_p95"] is not None
    ]
    e1_mean = sum(e1_values) / len(e1_values) if e1_values else None

    columns = [
        # 은아 기존 컬럼 (순서 유지)
        "scenario",
        "run",
        "speed_p95_mps",
        "baseline_speed_p95_mps",
        "runtime_impact_score",
        "odom_path_length_m",
        "evidence_scope",
        # 세연 추가 컬럼
        "cmd_vel_nav_positive_p95",
        "paired_baseline_speed_p95_mps",
        "runtime_impact_score_paired_baseline",
        "first_goal_time_s",
        "completed_goal_time_mean_s",
        "goals_succeeded",
        "goals_accepted",
        "observed_max_velocity_x",
        "capture_seconds",
        "traffic_samples_sha256",
    ]

    rows: list[dict[str, object]] = []
    for r in runs:
        speed = r["cmd_vel_positive_p95"]
        paired = e1_runs.get(r["run"], {}).get("cmd_vel_positive_p95")
        baseline_paired = paired if paired is not None else e1_mean
        rows.append(
            {
                "scenario": r["scenario"],
                "run": r["run"],
                "speed_p95_mps": speed,
                "baseline_speed_p95_mps": e1_mean,
                "runtime_impact_score": round(runtime_impact_score(speed, e1_mean), 6),
                "odom_path_length_m": r["odom_path_length_m"],
                "evidence_scope": "run_level_recomputed_from_raw_samples_by_seyeon",
                "cmd_vel_nav_positive_p95": r["cmd_vel_nav_positive_p95"],
                "paired_baseline_speed_p95_mps": baseline_paired,
                "runtime_impact_score_paired_baseline": round(
                    runtime_impact_score(speed, baseline_paired), 6
                ),
                "first_goal_time_s": r["first_goal_time_s"],
                "completed_goal_time_mean_s": r["completed_goal_time_mean_s"],
                "goals_succeeded": r["goals_succeeded"],
                "goals_accepted": r["goals_accepted"],
                "observed_max_velocity_x": r["observed_max_velocity_x"],
                "capture_seconds": r["capture_seconds"],
                "traffic_samples_sha256": r["source_sha256"].get(
                    "runtime/traffic_samples.json", ""
                ),
            }
        )

    csv_path = out_dir / "runtime_impact_input.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ("" if v is None else v) for k, v in row.items()})

    # 은아 기존 CSV와 값 대조
    comparison: dict[str, object] = {"available": False}
    if args.compare.exists():
        existing = {
            (r["scenario"], r["run"]): r
            for r in csv.DictReader(args.compare.open(encoding="utf-8"))
        }
        checks = 0
        matched = 0
        diffs: list[dict[str, object]] = []
        for row in rows:
            key = (row["scenario"], row["run"])
            if key not in existing:
                diffs.append({"key": "/".join(key), "issue": "은아 CSV에 없는 run"})
                continue
            old = existing[key]
            for field_name, old_field in (
                ("speed_p95_mps", "speed_p95_mps"),
                ("odom_path_length_m", "odom_path_length_m"),
                ("runtime_impact_score", "runtime_impact_score"),
            ):
                checks += 1
                old_value = float(old[old_field])
                new_value = float(row[field_name])
                if abs(old_value - new_value) <= 1e-6:
                    matched += 1
                else:
                    diffs.append(
                        {
                            "key": "/".join(key),
                            "field": field_name,
                            "euna": old_value,
                            "seyeon": new_value,
                            "abs_diff": abs(old_value - new_value),
                        }
                    )
        comparison = {
            "available": True,
            "compared_file": str(args.compare),
            "checks": checks,
            "matched": matched,
            "differences": diffs,
        }

    metadata = {
        "generated_at": datetime.now(KST).isoformat(),
        "from": "세연",
        "to": "은아",
        "purpose": "런타임 신뢰도 R 계산용 run 단위 실측 입력",
        "formula_preserved": "min(1, |speed_p95 - baseline_speed_p95| / baseline_speed_p95)",
        "baseline_definitions": {
            "baseline_speed_p95_mps": f"{BASELINE_SCENARIO} 유효 실행 3회의 양의 /cmd_vel p95 평균",
            "paired_baseline_speed_p95_mps": (
                f"같은 run 번호의 {BASELINE_SCENARIO} 실행. 짝이 없는 E5는 {BASELINE_SCENARIO} 평균"
            ),
        },
        "measurement_basis": (
            "runtime/traffic_samples.json, odometry_samples.json, "
            "navigation_goal_events_final.json 원시 표본에서 재계산. "
            "navigation_summary.json 저장값과 60/60 교차 확인 완료"
        ),
        "evidence_scope_change": {
            "before": "scenario_aggregate_user_reported_not_independent_run_measurement",
            "after": "run_level_recomputed_from_raw_samples_by_seyeon",
            "note": (
                "은아의 runtime_results/runtime_impact_scores.csv(시나리오 5줄)에 남아 있는 "
                "user-reported 플래그를 이 파일 기준으로 갱신 요청"
            ),
        },
        "limitations": [
            "속도 단일 지표이며 지연·누락은 측정 범위 밖",
            "E5는 /imu 값 변화가 있으나 제어 속도에는 반영되지 않음. R=0이 무변화 전체를 뜻하지 않음",
            "E1·E4는 의도된 제어 속도 변경이 없는 실행이므로 R=0이 탐지 성능을 뜻하지 않음",
            "5개 조건·조건당 3회의 탐색 실험 범위",
        ],
        "comparison_with_existing_euna_csv": comparison,
        "rows": rows,
    }
    metadata_path = out_dir / "runtime_impact_input_metadata.json"
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"전달 CSV : {csv_path}")
    print(f"메타데이터: {metadata_path}")
    print()
    header = f"{'run':<10} {'p95':>7} {'nav p95':>8} {'R':>6} {'R(짝기준)':>10} {'1st goal':>9}"
    print(header)
    print("-" * len(header))
    for row in rows:
        print(
            f"{row['scenario']+'/'+row['run']:<10} "
            f"{row['speed_p95_mps']:>7.3f} "
            f"{row['cmd_vel_nav_positive_p95']:>8.3f} "
            f"{row['runtime_impact_score']:>6.3f} "
            f"{row['runtime_impact_score_paired_baseline']:>10.3f} "
            f"{row['first_goal_time_s']:>9.2f}"
        )
    print()
    if comparison.get("available"):
        print(
            f"은아 기존 CSV 대조: {comparison['matched']}/{comparison['checks']} 일치, "
            f"차이 {len(comparison['differences'])}건"
        )
        for diff in comparison["differences"]:
            print("  ", diff)
    else:
        print("은아 기존 CSV를 찾지 못해 대조를 건너뜀")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
