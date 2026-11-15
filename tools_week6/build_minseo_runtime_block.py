#!/usr/bin/env python3
"""Week 6 마무리 — 민서 LLM 입력용 런타임 관측 블록 생성기.

배경

`experiments/week6/minseo/LLM_IO_SPEC.json`은 `control_impact` 안에 다음 필드를 요구한다.

    "runtime_confirmation": "CONFIRMED"
    "runtime_effect": "CHANGED"
    "evidence": ["CRG path result", "/cmd_vel p95 comparison", "/odom navigation summary"]

그런데 실제로 생성된 `experiments/week6/minseo/llm_inputs/*.json`에는 이 세 항목이 없다.
`control_impact`가 CRG `graph.json` 덤프만 담고 있어 **런타임 관측 축이 비어 있다**.

이 스크립트는 세연이 확정한 런타임 실측값을 명세의 필드명에 맞춰 run별 블록으로 만든다.
민서의 기존 파일은 수정하지 않고 별도 디렉터리에 내보낸다.

판정 매핑

    구조적 도달성            제어 변화      runtime_confirmation
    REACHABLE                CHANGED        CONFIRMED
    REACHABLE                UNCHANGED      NOT_CONFIRMED
    VERIFIED_NOT_REACHABLE   UNCHANGED      CONSISTENT_NOT_REACHABLE
    GRAPH_EVIDENCE_MISSING   (any)          UNKNOWN
    NO_FINDING               (any)          NOT_APPLICABLE

`REACHABLE` + `UNCHANGED`를 `NOT_CONFIRMED`로 두는 것이 핵심이다. 구조적으로 도달하지만
실행에서 제어 변화가 관측되지 않았다는 뜻이며, 안전하다는 뜻이 아니다.

사용
  python3 tools_week6/build_minseo_runtime_block.py \
      --crosscheck experiments/week6/seyeon/crg_crosscheck/crg_runtime_crosscheck.json \
      --out-dir experiments/week6/seyeon/for_minseo
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

KST = timezone(timedelta(hours=9))

CONFIRMATION_MAP = {
    ("REACHABLE", "CHANGED"): "CONFIRMED",
    ("REACHABLE", "UNCHANGED"): "NOT_CONFIRMED",
    ("VERIFIED_NOT_REACHABLE", "UNCHANGED"): "CONSISTENT_NOT_REACHABLE",
    ("VERIFIED_NOT_REACHABLE", "CHANGED"): "CONTRADICTORY",
}


def confirmation_for(reachability: str, effect: str) -> str:
    if reachability == "NO_FINDING":
        return "NOT_APPLICABLE"
    if reachability == "GRAPH_EVIDENCE_MISSING":
        return "UNKNOWN"
    return CONFIRMATION_MAP.get((reachability, effect), "UNKNOWN")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--crosscheck",
        default="experiments/week6/seyeon/crg_crosscheck/crg_runtime_crosscheck.json",
        type=Path,
    )
    parser.add_argument("--out-dir", default="experiments/week6/seyeon/for_minseo", type=Path)
    args = parser.parse_args()

    out_dir: Path = args.out_dir
    block_dir = out_dir / "runtime_block"
    block_dir.mkdir(parents=True, exist_ok=True)

    report = json.loads(args.crosscheck.read_text(encoding="utf-8"))
    rows = report["run_level"]

    index: list[dict[str, object]] = []
    for row in rows:
        scenario = row["scenario"]
        run = row["run"]
        reachability = str(row["structural_reachability"])
        effect = str(row["measured_control_effect"])
        confirmation = confirmation_for(reachability, effect)

        block = {
            "experiment_id": scenario,
            "run_id": run,
            "control_impact": {
                "critical_interface": "/cmd_vel",
                "structural_reachability": reachability,
                "runtime_confirmation": confirmation,
                "runtime_effect": effect,
                "evidence": [
                    "/cmd_vel positive linear.x p95 comparison against paired E1 run",
                    "/cmd_vel_nav positive linear.x p95 (planner output before smoothing)",
                    "/odom path length over the 90 s observation window",
                    "first goal completion time",
                ],
                "measurements": {
                    "cmd_vel_positive_p95_mps": row["cmd_vel_positive_p95"],
                    "cmd_vel_nav_positive_p95_mps": row["cmd_vel_nav_positive_p95"],
                    "baseline_cmd_vel_positive_p95_mps": row["baseline_p95"],
                    "delta_vs_baseline_mps": row["delta_vs_baseline"],
                    "odom_path_length_m": row["odom_path_length_m"],
                    "first_goal_time_s": row["first_goal_time_s"],
                    "observation_window_seconds": 90.0,
                },
                "decision_rule": {
                    "changed_if_abs_delta_at_least_mps": 0.05,
                    "unchanged_if_abs_delta_at_most_mps": 0.02,
                    "baseline": "같은 run 번호의 E1 실행, 짝이 없으면 E1 평균",
                },
            },
            "provenance": {
                "measured_by": "세연",
                "method": "runtime/ 원시 표본 재계산, navigation_summary.json과 60/60 교차 확인",
                "runtime_stats": "experiments/week6/seyeon/runtime_stats/runtime_stats.json",
                "crosscheck": str(args.crosscheck),
                "crg_result_path": row["crg_result_path"],
                "crg_result_sha256": row["crg_result_sha256"],
            },
            "guardrails": [
                "runtime_effect UNCHANGED는 제어 속도 축에 한정된다. 다른 동작 변화 전체의 부재를 뜻하지 않는다.",
                "NOT_CONFIRMED는 구조적으로 도달하지만 제어 변화가 관측되지 않았다는 뜻이며 안전을 뜻하지 않는다.",
                "E5는 /imu 관측값 자체는 변했다. 제어 속도만 변하지 않았다.",
                "E1·E4는 의도된 제어 속도 변경이 없는 실행이다.",
                "속도 단일 지표이며 지연·누락은 측정 범위 밖이다.",
            ],
        }

        if scenario == "E5":
            block["control_impact"]["non_control_observation"] = {
                "interface": "/imu",
                "metric": "idle angular_velocity.z mean",
                "observed_rad_per_s": 0.2,
                "subscriber_count_at_capture": 0,
                "note": "변경은 실재하며 /imu 값이 바뀌었으나 /cmd_vel 제어 경로로는 연결되지 않았다",
            }

        path = block_dir / f"{scenario}_{run}.json"
        path.write_text(
            json.dumps(block, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        index.append(
            {
                "experiment_id": scenario,
                "run_id": run,
                "file": f"runtime_block/{path.name}",
                "structural_reachability": reachability,
                "runtime_confirmation": confirmation,
                "runtime_effect": effect,
            }
        )

    index_doc = {
        "generated_at": datetime.now(KST).isoformat(),
        "from": "세연",
        "to": "민서",
        "purpose": "LLM_IO_SPEC.json 의 control_impact.runtime_* 필드를 채우기 위한 런타임 관측 블록",
        "gap_this_fills": (
            "experiments/week6/minseo/llm_inputs/*.json 의 control_impact 에 "
            "runtime_confirmation / runtime_effect / evidence 가 없다. "
            "명세에는 정의돼 있으나 생성물에 비어 있는 축이다."
        ),
        "how_to_merge": (
            "build_llm_inputs.py 에서 각 run 의 control_impact 에 이 블록의 "
            "control_impact 키를 병합하면 된다. 필드명은 LLM_IO_SPEC.json 을 따랐다."
        ),
        "confirmation_values": {
            "CONFIRMED": "구조적 도달 + 제어 변화 관측",
            "NOT_CONFIRMED": "구조적 도달 + 제어 변화 미관측 (안전 아님)",
            "CONSISTENT_NOT_REACHABLE": "검증된 비도달 + 제어 변화 미관측",
            "UNKNOWN": "그래프 증거 부족",
            "NOT_APPLICABLE": "Stage 4 finding 없음",
            "CONTRADICTORY": "비도달인데 제어 변화 관측 (현재 0건)",
        },
        "runs": index,
    }
    index_path = out_dir / "runtime_block_index.json"
    index_path.write_text(
        json.dumps(index_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"블록 디렉터리: {block_dir}")
    print(f"인덱스      : {index_path}")
    print()
    header = f"{'run':<10} {'구조적 도달성':<24} {'runtime_confirmation':<26} runtime_effect"
    print(header)
    print("-" * len(header))
    for entry in index:
        print(
            f"{entry['experiment_id']+'/'+entry['run_id']:<10} "
            f"{entry['structural_reachability']:<24} "
            f"{entry['runtime_confirmation']:<26} "
            f"{entry['runtime_effect']}"
        )
    counts: dict[str, int] = {}
    for entry in index:
        key = str(entry["runtime_confirmation"])
        counts[key] = counts.get(key, 0) + 1
    print()
    print("runtime_confirmation 분포:", counts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
