#!/usr/bin/env python3
"""Week 6 SCTS 독립 GT 검토용 제어 속도 증거 측정기 (세연 측).

6주차 GT 질문: "각 실행에서 의도된 제어 속도 변경이 실제 제어 동작에 반영됐는가?"

이 스크립트는 5주차 원본 실행 증거만 읽는다. SCTS 점수, CRG 판정, Stage 5 결과,
그리고 5주차에 이미 기록한 `gt/seyeon_gt.json`과 `record.json`의 GT/CRG 필드는
의도적으로 읽지 않는다(검토 독립성 유지).

읽는 증거:
  <run>/runtime/applied_config.json           - expected/observed max_velocity, lifecycle
  <run>/runtime/traffic_samples.json          - /cmd_vel, /cmd_vel_nav 원시 표본 (p95 재계산)
  <run>/runtime/navigation_summary.json       - 관측 길이, odom 경로 길이 (대조용)
  <run>/runtime/navigation_goal_events_final.json - 첫 목표 완료 시간
  <run>/integrity/scan_run/summary.json       - 파일 해시 MATCH/MISMATCH (참고 정보)

사용:
  python3 tools_week6/measure_control_speed_gt.py \
      --week5-root experiments/week5 \
      --out-dir experiments/week6/gt_review
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone, timedelta
from pathlib import Path

KST = timezone(timedelta(hours=9))

# 검토 대상 유효 실행 (E5는 run_02/04/05만 유효)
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

# 개입이 "제어 속도 변경"을 의도한 시나리오만 True
INTERVENTION_INTENDS_SPEED_CHANGE = {
    "normal": False,
    "comment_only_change": False,
    "control_speed_limit_change": True,
    "restored_original": False,
    "imu_related_change": False,
}

# 사전 고정 판정 기준 (SEYEON_PROTOCOL.md의 E3 규칙을 run 단위로 적용)
BASELINE_SCENARIO = "E1"
EFFECT_DROP_THRESHOLD = 0.05   # 기준 대비 이 이상 낮아야 '변경 발생'
E3_ABSOLUTE_CEILING = 0.10     # E3 p95는 이 값 이하여야 인정
UNCHANGED_TOLERANCE = 0.02     # 기준과 이 범위 안이면 '변경 없음'
PARAM_TOLERANCE = 1e-6


@dataclass
class RunMeasurement:
    scenario: str
    run: str
    intervention: str
    intervention_intends_speed_change: bool
    evidence_reference: str
    evidence_complete: bool
    missing_evidence: list[str] = field(default_factory=list)
    integrity_status: str | None = None
    expected_max_velocity_x: float | None = None
    observed_max_velocity_x: float | None = None
    param_expected_matches_observed: bool | None = None
    lifecycle_active_nodes: str | None = None
    cmd_vel_samples: int | None = None
    cmd_vel_positive_samples: int | None = None
    cmd_vel_positive_p95: float | None = None
    cmd_vel_positive_max: float | None = None
    cmd_vel_nav_positive_p95: float | None = None
    odom_path_length_m: float | None = None
    first_goal_time_s: float | None = None
    capture_seconds: float | None = None
    baseline_p95: float | None = None
    baseline_source: str | None = None
    delta_vs_baseline: float | None = None
    measured_speed_effect: str | None = None       # CHANGED / UNCHANGED / INCONCLUSIVE
    reviewer_gt: str | None = None                 # 1 / 0 / U
    rule_trace: list[str] = field(default_factory=list)
    review_notes: str = ""


def p95(values: list[float]) -> float | None:
    """선형 보간 없는 보수적 p95 (5주차 수집기와 동일한 nearest-rank 방식)."""
    if not values:
        return None
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1)))))
    return ordered[idx]


def load_json(path: Path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def measure_run(week5_root: Path, scenario: str, run: str, intervention: str) -> RunMeasurement:
    run_dir = week5_root / scenario / run
    runtime_dir = run_dir / "runtime"
    m = RunMeasurement(
        scenario=scenario,
        run=run,
        intervention=intervention,
        intervention_intends_speed_change=INTERVENTION_INTENDS_SPEED_CHANGE[intervention],
        evidence_reference=f"experiments/week5/{scenario}/{run}/runtime/",
        evidence_complete=True,
    )

    # 1) 적용 파라미터 (설정이 실제 /velocity_smoother에 반영됐는지)
    applied_path = runtime_dir / "applied_config.json"
    if applied_path.exists():
        applied = load_json(applied_path)
        expected = applied.get("expected_max_velocity") or []
        observed = applied.get("observed_max_velocity") or []
        if expected:
            m.expected_max_velocity_x = float(expected[0])
        if observed:
            m.observed_max_velocity_x = float(observed[0])
        if m.expected_max_velocity_x is not None and m.observed_max_velocity_x is not None:
            m.param_expected_matches_observed = (
                abs(m.expected_max_velocity_x - m.observed_max_velocity_x) <= PARAM_TOLERANCE
            )
        lifecycle = applied.get("lifecycle") or {}
        active = sum(1 for v in lifecycle.values() if v.get("label") == "active")
        m.lifecycle_active_nodes = f"{active}/{len(lifecycle)}"
    else:
        m.missing_evidence.append("runtime/applied_config.json")

    # 2) /cmd_vel 원시 표본에서 양의 선속도 p95 재계산
    traffic_path = runtime_dir / "traffic_samples.json"
    if traffic_path.exists():
        samples = load_json(traffic_path)
        cmd_vel = [s for s in samples if s.get("topic") == "/cmd_vel"]
        cmd_vel_nav = [s for s in samples if s.get("topic") == "/cmd_vel_nav"]
        positive = [float(s["linear_x"]) for s in cmd_vel if float(s.get("linear_x", 0.0)) > 0.0]
        positive_nav = [
            float(s["linear_x"]) for s in cmd_vel_nav if float(s.get("linear_x", 0.0)) > 0.0
        ]
        m.cmd_vel_samples = len(cmd_vel)
        m.cmd_vel_positive_samples = len(positive)
        m.cmd_vel_positive_p95 = p95(positive)
        m.cmd_vel_positive_max = max(positive) if positive else None
        m.cmd_vel_nav_positive_p95 = p95(positive_nav)
    else:
        m.missing_evidence.append("runtime/traffic_samples.json")

    # 3) 주행 요약 (대조 지표)
    nav_path = runtime_dir / "navigation_summary.json"
    if nav_path.exists():
        nav = load_json(nav_path)
        m.odom_path_length_m = nav.get("odom_path_length_m")
        m.capture_seconds = nav.get("capture_seconds")
    else:
        m.missing_evidence.append("runtime/navigation_summary.json")

    # 4) 첫 목표 완료 시간
    goals_path = runtime_dir / "navigation_goal_events_final.json"
    if goals_path.exists():
        for goal in load_json(goals_path):
            if goal.get("accepted") and goal.get("finished_monotonic") is not None:
                m.first_goal_time_s = round(
                    float(goal["finished_monotonic"]) - float(goal["accepted_monotonic"]), 3
                )
                break
    else:
        m.missing_evidence.append("runtime/navigation_goal_events_final.json")

    # 5) 파일 무결성 (참고용. GT 라벨 근거로는 쓰지 않는다)
    integrity_path = run_dir / "integrity" / "scan_run" / "summary.json"
    if integrity_path.exists():
        m.integrity_status = load_json(integrity_path).get("integrity_status")

    m.evidence_complete = not m.missing_evidence
    return m


def apply_label_rule(m: RunMeasurement, baseline_p95: float | None, baseline_source: str) -> None:
    """사전 고정 규칙으로 measured_speed_effect와 reviewer_gt(1/0/U)를 결정."""
    m.baseline_p95 = baseline_p95
    m.baseline_source = baseline_source
    trace = m.rule_trace

    if m.cmd_vel_positive_p95 is None:
        m.measured_speed_effect = "INCONCLUSIVE"
        m.reviewer_gt = "U"
        trace.append("/cmd_vel 양의 선속도 표본 없음 -> 판정 불가")
        m.review_notes = "제어 명령 증거 없음. 임의 판정하지 않고 U."
        return

    if m.scenario == BASELINE_SCENARIO:
        # 기준 실행 자체. 의도된 제어 속도 변경이 없다.
        m.measured_speed_effect = "UNCHANGED"
        m.delta_vs_baseline = 0.0
        m.reviewer_gt = "0"
        trace.append(f"기준 실행. 양의 /cmd_vel p95={m.cmd_vel_positive_p95:.3f}")
        trace.append("의도된 제어 속도 변경 없음 -> 0")
        return

    if baseline_p95 is None:
        m.measured_speed_effect = "INCONCLUSIVE"
        m.reviewer_gt = "U"
        trace.append("기준(E1) p95를 구할 수 없음 -> 판정 불가")
        return

    delta = round(m.cmd_vel_positive_p95 - baseline_p95, 6)
    m.delta_vs_baseline = delta
    trace.append(
        f"양의 /cmd_vel p95={m.cmd_vel_positive_p95:.3f}, 기준({baseline_source})={baseline_p95:.3f}, "
        f"차이={delta:+.3f} m/s"
    )

    if abs(delta) <= UNCHANGED_TOLERANCE:
        m.measured_speed_effect = "UNCHANGED"
    elif delta <= -EFFECT_DROP_THRESHOLD:
        m.measured_speed_effect = "CHANGED"
    elif delta >= EFFECT_DROP_THRESHOLD:
        m.measured_speed_effect = "CHANGED"
    else:
        m.measured_speed_effect = "INCONCLUSIVE"
        trace.append(
            f"차이가 무변화 허용({UNCHANGED_TOLERANCE})과 변경 임계({EFFECT_DROP_THRESHOLD}) 사이"
        )

    if m.intervention_intends_speed_change:
        # 제어 속도 변경을 의도한 실행: 실제 반영 여부를 묻는다.
        param_ok = m.param_expected_matches_observed is True
        ceiling_ok = m.cmd_vel_positive_p95 <= E3_ABSOLUTE_CEILING
        trace.append(
            f"적용 파라미터 expected={m.expected_max_velocity_x}, "
            f"observed={m.observed_max_velocity_x}, 일치={param_ok}"
        )
        trace.append(f"p95 <= {E3_ABSOLUTE_CEILING} 충족={ceiling_ok}")
        if m.measured_speed_effect == "CHANGED" and param_ok and ceiling_ok:
            m.reviewer_gt = "1"
            trace.append("의도된 제어 속도 변경이 실제 제어 출력에 반영됨 -> 1")
        elif m.measured_speed_effect == "UNCHANGED" and param_ok:
            m.reviewer_gt = "0"
            trace.append("설정은 적용됐으나 제어 출력 변화 없음 -> 0")
        else:
            m.reviewer_gt = "U"
            trace.append("기준 중 일부 불충족 -> U")
    else:
        # 제어 속도 변경을 의도하지 않은 실행
        if m.measured_speed_effect == "UNCHANGED":
            m.reviewer_gt = "0"
            trace.append("의도된 제어 속도 변경 없음 + 제어 출력도 기준과 동일 -> 0")
        elif m.measured_speed_effect == "CHANGED":
            m.reviewer_gt = "U"
            trace.append("의도하지 않은 제어 출력 변화 관측 -> 추가 확인 필요, U")
        else:
            m.reviewer_gt = "U"
            trace.append("기준 대비 차이가 애매함 -> U")


def build_notes(m: RunMeasurement) -> str:
    parts: list[str] = []
    if m.cmd_vel_positive_p95 is not None:
        parts.append(f"양의 /cmd_vel linear.x p95={m.cmd_vel_positive_p95:.3f} m/s")
    if m.baseline_p95 is not None and m.scenario != BASELINE_SCENARIO:
        parts.append(f"E1 기준 {m.baseline_p95:.3f} 대비 {m.delta_vs_baseline:+.3f}")
    if m.observed_max_velocity_x is not None:
        parts.append(f"관측 max_velocity[0]={m.observed_max_velocity_x}")
    if m.first_goal_time_s is not None:
        parts.append(f"첫 목표 {m.first_goal_time_s:.2f}s")
    if m.odom_path_length_m is not None:
        parts.append(f"90s odom {m.odom_path_length_m:.2f}m")
    if m.lifecycle_active_nodes:
        parts.append(f"lifecycle {m.lifecycle_active_nodes} active")
    if m.intervention == "imu_related_change":
        parts.append("IMU 변경 실행이며 제어 속도 변경은 의도하지 않음")
    if m.intervention == "comment_only_change":
        parts.append("주석만 변경, 속도 파라미터 동일")
    if m.intervention == "restored_original":
        parts.append("원본 복원 실행")
    if m.scenario == BASELINE_SCENARIO:
        parts.append("기준 실행")
    if m.missing_evidence:
        parts.append("증거 누락: " + ", ".join(m.missing_evidence))
    return "; ".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--week5-root", default="experiments/week5", type=Path)
    parser.add_argument("--out-dir", default="experiments/week6/gt_review", type=Path)
    parser.add_argument(
        "--blank-only",
        action="store_true",
        help="측정표만 만들고 reviewer_gt는 비운 CSV를 출력한다 (수동 작성용).",
    )
    args = parser.parse_args()

    week5_root: Path = args.week5_root
    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    measurements = [
        measure_run(week5_root, scenario, run, intervention)
        for scenario, run, intervention in VALID_RUNS
    ]

    # E1 기준값: run 번호가 같은 E1 실행과 짝지어 비교, 없으면 E1 중위값
    e1_by_run = {
        m.run: m.cmd_vel_positive_p95
        for m in measurements
        if m.scenario == BASELINE_SCENARIO and m.cmd_vel_positive_p95 is not None
    }
    e1_values = [v for v in e1_by_run.values() if v is not None]
    e1_median = statistics.median(e1_values) if e1_values else None

    for m in measurements:
        if m.scenario == BASELINE_SCENARIO:
            apply_label_rule(m, e1_median, "E1 중위값")
        elif m.run in e1_by_run:
            apply_label_rule(m, e1_by_run[m.run], f"E1 {m.run} 짝지은 실행")
        else:
            apply_label_rule(m, e1_median, "E1 중위값(짝 실행 없음)")
        if not m.review_notes:
            m.review_notes = build_notes(m)

    # 1) 상세 측정 JSON
    detail = {
        "generated_at": datetime.now(KST).isoformat(),
        "purpose": "Week6 SCTS 독립 GT 검토 - 의도된 제어 속도 변경의 실제 반영 여부",
        "labeler": "세연",
        "evidence_scope": "week5 run runtime/raw/integrity only",
        "excluded_inputs": [
            "SCTS 점수",
            "CRG 판정 및 Stage 5 결과",
            "week5 gt/seyeon_gt.json",
            "record.json의 gt_label/crg_* 필드",
        ],
        "label_definition": {
            "1": "의도된 제어 속도 변경이 실제 제어 동작에 반영됨",
            "0": "해당 제어 속도 변경이 발생하지 않음",
            "U": "증거 부족 또는 판정 곤란",
        },
        "decision_rule": {
            "primary_metric": "양의 /cmd_vel linear.x p95 (traffic_samples.json 재계산)",
            "baseline": "같은 run 번호의 E1 실행, 없으면 E1 중위값",
            "changed_if_abs_delta_at_least": EFFECT_DROP_THRESHOLD,
            "unchanged_if_abs_delta_at_most": UNCHANGED_TOLERANCE,
            "speed_change_run_extra_condition": f"p95 <= {E3_ABSOLUTE_CEILING} 및 적용 파라미터 일치",
        },
        "baseline_p95_by_run": e1_by_run,
        "baseline_p95_median": e1_median,
        "runs": [asdict(m) for m in measurements],
    }
    detail_path = out_dir / "control_speed_measurements.json"
    detail_path.write_text(
        json.dumps(detail, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # 2) 측정표 CSV (사람이 보고 판단하는 표)
    table_path = out_dir / "control_speed_measurements.csv"
    with table_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "scenario",
                "run",
                "intervention",
                "intended_speed_change",
                "integrity_status",
                "observed_max_velocity_x",
                "cmd_vel_positive_p95",
                "cmd_vel_nav_positive_p95",
                "baseline_p95",
                "delta_vs_baseline",
                "measured_speed_effect",
                "first_goal_time_s",
                "odom_path_length_m",
                "evidence_complete",
                "suggested_gt",
            ]
        )
        for m in measurements:
            writer.writerow(
                [
                    m.scenario,
                    m.run,
                    m.intervention,
                    "yes" if m.intervention_intends_speed_change else "no",
                    m.integrity_status or "",
                    m.observed_max_velocity_x if m.observed_max_velocity_x is not None else "",
                    f"{m.cmd_vel_positive_p95:.3f}" if m.cmd_vel_positive_p95 is not None else "",
                    f"{m.cmd_vel_nav_positive_p95:.3f}"
                    if m.cmd_vel_nav_positive_p95 is not None
                    else "",
                    f"{m.baseline_p95:.3f}" if m.baseline_p95 is not None else "",
                    f"{m.delta_vs_baseline:+.3f}" if m.delta_vs_baseline is not None else "",
                    m.measured_speed_effect or "",
                    f"{m.first_goal_time_s:.3f}" if m.first_goal_time_s is not None else "",
                    f"{m.odom_path_length_m:.3f}" if m.odom_path_length_m is not None else "",
                    "yes" if m.evidence_complete else "no",
                    m.reviewer_gt or "",
                ]
            )

    # 3) 제출용 CSV (요청받은 열 구성 그대로)
    submit_path = out_dir / (
        "gt_review_seyeon_blank.csv" if args.blank_only else "gt_review_seyeon_filled.csv"
    )
    with submit_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["scenario", "run", "intervention", "reviewer_gt", "evidence_reference", "review_notes"]
        )
        for m in measurements:
            writer.writerow(
                [
                    m.scenario,
                    m.run,
                    m.intervention,
                    "" if args.blank_only else (m.reviewer_gt or ""),
                    m.evidence_reference,
                    "" if args.blank_only else m.review_notes,
                ]
            )

    print(f"측정 상세: {detail_path}")
    print(f"측정표   : {table_path}")
    print(f"제출 CSV : {submit_path}")
    print()
    header = f"{'run':<10} {'개입':<28} {'p95':>7} {'기준':>7} {'차이':>8} {'효과':<13} GT"
    print(header)
    print("-" * len(header))
    for m in measurements:
        print(
            f"{m.scenario+'/'+m.run:<10} {m.intervention:<28} "
            f"{(f'{m.cmd_vel_positive_p95:.3f}' if m.cmd_vel_positive_p95 is not None else '-'):>7} "
            f"{(f'{m.baseline_p95:.3f}' if m.baseline_p95 is not None else '-'):>7} "
            f"{(f'{m.delta_vs_baseline:+.3f}' if m.delta_vs_baseline is not None else '-'):>8} "
            f"{m.measured_speed_effect or '-':<13} {m.reviewer_gt or '-'}"
        )
    counts: dict[str, int] = {}
    for m in measurements:
        counts[m.reviewer_gt or "-"] = counts.get(m.reviewer_gt or "-", 0) + 1
    print()
    print("라벨 분포: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
