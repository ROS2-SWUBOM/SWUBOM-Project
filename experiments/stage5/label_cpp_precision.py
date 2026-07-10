#!/usr/bin/env python3
"""
experiments/stage5/label_cpp_precision.py

C++ 토픽 추출 precision 라벨러 (규칙 기반, construction-check 방식).

measure_cpp_extraction 의 honest_caveat —
    "clean_valid_topic_syntax 는 '문법 통과'지 '정답' 아님
     — frame_id/param 이 섞일 수 있어 수동 라벨 필요"
— 를 해소한다.

손으로 찍는 대신 **snippet 증거에서 결정적으로 판정 가능한 규칙**만 적용해
라벨을 파생시킨다(verify_ground_truth 와 같은 철학: 라벨을 구현이 아니라
규칙과 대조 → 1인 라벨의 주관성을 코드로 방어).

판정 규칙
---------
FP-R1  snippet 이 `.ns =` 또는 `frame_id` 대입 → ROS 인터페이스명이 아님
       (marker namespace / TF frame 이 문자열 리터럴로 잡힌 경우)
FP-R2  snippet 의 호출 종류가 라벨된 kind 와 불일치
       (예: kind=subscribers 인데 snippet 은 create_publisher)
FP-R3  kind=service_clients 인데 동일 (package, topic) 이 action_clients 에도 존재
       → rclcpp_action::create_client 와 create_client 의 모호성으로 인한 중복
UNC-R4 snippet 증거가 create_* 호출이 아니라 declare_parameter/get_parameter
       → 값은 맞을 수 있으나 증거가 파라미터라 단정 불가 → uncertain (수동 확인)
TP     위 어디에도 걸리지 않음 (create_* 리터럴 인자로 판정)

precision 은 uncertain 처리에 따라 상/하한을 함께 보고한다(단일 숫자로 뭉치지 않음).

실행:
    python experiments/stage5/label_cpp_precision.py
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_SHEET = ROOT / "experiments" / "stage5" / "cpp_topic_precision_labeling.csv"
DEFAULT_METRICS = ROOT / "output" / "_audit" / "cpp_precision_metrics.json"

TP, FP, UNCERTAIN = "TP", "FP", "UNCERTAIN"

# FP-R1: 인터페이스가 아닌 문자열 대입 (marker ns / TF frame)
_NON_INTERFACE = re.compile(r"\.ns\s*=|frame_id\s*=")

# FP-R2: snippet 이 드러내는 호출 종류
_CALL_KIND = {
    "create_publisher": "publishers",
    "create_subscription": "subscribers",
    "create_service": "services",
}

# UNC-R4: 증거가 파라미터 선언/조회
_PARAM_EVIDENCE = re.compile(r"declare_parameter\s*\(|get_parameter(_or)?\s*\(")


def classify(row: dict, action_keys: set[tuple[str, str]]) -> tuple[str, str]:
    """(label, note) 반환. 규칙 우선순위: R1 → R2 → R3 → R4 → TP."""
    kind = row["kind"]
    snippet = row["snippet"]
    key = (row["package"], row["topic"])

    if _NON_INTERFACE.search(snippet):
        return FP, "FP-R1: marker ns / frame_id 대입 — ROS 인터페이스명 아님"

    for call, implied_kind in _CALL_KIND.items():
        if call in snippet and kind != implied_kind:
            return FP, f"FP-R2: snippet 은 {call} 인데 kind={kind} — 종류 불일치"

    if kind == "service_clients" and key in action_keys:
        return FP, "FP-R3: 동일 (pkg,topic) 이 action_clients 에도 존재 — create_client 모호성 중복"

    if _PARAM_EVIDENCE.search(snippet):
        return UNCERTAIN, "UNC-R4: 증거가 declare_parameter/get_parameter — create_* 리터럴 아님"

    return TP, "TP: create_* 리터럴 인자로 판정"


def _ratio(num: int, den: int) -> float:
    return num / den if den else 0.0


def main() -> int:
    ap = argparse.ArgumentParser(description="C++ 토픽 추출 precision 규칙 기반 라벨러")
    ap.add_argument("--sheet", type=Path, default=DEFAULT_SHEET)
    ap.add_argument("--metrics", type=Path, default=DEFAULT_METRICS)
    args = ap.parse_args()

    if not args.sheet.exists():
        print(f"[ERROR] 워크시트 없음: {args.sheet}")
        return 1

    with args.sheet.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    # FP-R3 판정을 위해 action_clients 로 잡힌 (package, topic) 집합을 먼저 만든다
    action_keys = {
        (r["package"], r["topic"]) for r in rows if r["kind"] == "action_clients"
    }

    counts = {TP: 0, FP: 0, UNCERTAIN: 0}
    per_kind: dict[str, dict[str, int]] = {}
    for row in rows:
        label, note = classify(row, action_keys)
        row["seyeon_label"] = label
        row["notes"] = note
        counts[label] += 1
        bucket = per_kind.setdefault(row["kind"], {TP: 0, FP: 0, UNCERTAIN: 0})
        bucket[label] += 1

    with args.sheet.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    total = len(rows)
    tp, fp, unc = counts[TP], counts[FP], counts[UNCERTAIN]

    # uncertain 을 한쪽으로 뭉치지 않고 상/하한을 함께 보고
    p_strict = _ratio(tp, total)                 # uncertain 을 전부 FP 로 간주
    p_lenient = _ratio(tp + unc, total)          # uncertain 을 전부 TP 로 간주
    p_resolved = _ratio(tp, tp + fp)             # uncertain 제외한 확정 집합

    metrics = {
        "experiment": "cpp_topic_extraction_precision",
        "sample_unit": "extracted (package, kind, topic) triple",
        "labeling": "rule-based construction-check (수동 라벨 대체, 감사 가능)",
        "counts": {"total": total, "tp": tp, "fp": fp, "uncertain": unc},
        "precision": {
            "strict_uncertain_as_fp": round(p_strict, 4),
            "lenient_uncertain_as_tp": round(p_lenient, 4),
            "resolved_excluding_uncertain": round(p_resolved, 4),
        },
        "precision_fraction": {
            "strict": f"{tp}/{total}",
            "lenient": f"{tp + unc}/{total}",
            "resolved": f"{tp}/{tp + fp}",
        },
        "per_kind": per_kind,
        "fp_breakdown": _rule_breakdown(rows, FP),
        "uncertain_rows": [
            {"package": r["package"], "kind": r["kind"], "topic": r["topic"],
             "snippet": r["snippet"]}
            for r in rows if r["seyeon_label"] == UNCERTAIN
        ],
        "limitations": [
            "recall 은 runtime ground truth 부재로 미측정 (compare_cpp_vs_runtime 필요).",
            "라벨은 snippet 증거로 결정 가능한 규칙만 적용 — UNCERTAIN 은 수동 확인 대상.",
            "표본은 리터럴 토픽 82건뿐. 파라미터화된 토픽(type_only)은 이 집합에 없음(Tier3).",
        ],
    }
    args.metrics.parent.mkdir(parents=True, exist_ok=True)
    args.metrics.write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=" * 78)
    print("C++ 토픽 추출 precision — 규칙 기반 라벨링 결과")
    print("=" * 78)
    print(f"  표본(추출된 리터럴 토픽) : {total}")
    print(f"  TP / FP / UNCERTAIN      : {tp} / {fp} / {unc}")
    print("-" * 78)
    print(f"  Precision (strict,  UNC=FP) : {tp}/{total} = {p_strict:.3f}")
    print(f"  Precision (lenient, UNC=TP) : {tp + unc}/{total} = {p_lenient:.3f}")
    print(f"  Precision (확정 집합만)      : {tp}/{tp + fp} = {p_resolved:.3f}")
    print("-" * 78)
    print("  FP 사유별:")
    for rule, n in sorted(metrics["fp_breakdown"].items()):
        print(f"    {rule:6} : {n}")
    print("  UNCERTAIN (수동 확인 필요):")
    for r in metrics["uncertain_rows"]:
        print(f"    {r['package']}/{r['kind']}/{r['topic']}")
    print("-" * 78)
    print("  ⚠️ recall 은 runtime GT 부재로 미측정 (별도)")
    print(f"  라벨 반영: {args.sheet}")
    print(f"  지표 저장: {args.metrics}")
    print("=" * 78)
    return 0


def _rule_breakdown(rows: list[dict], label: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in rows:
        if r["seyeon_label"] != label:
            continue
        rule = r["notes"].split(":", 1)[0]
        out[rule] = out.get(rule, 0) + 1
    return out


if __name__ == "__main__":
    raise SystemExit(main())
