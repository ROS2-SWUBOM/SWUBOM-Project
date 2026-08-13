#!/usr/bin/env python3
"""LLM 분류 결과를 규칙 결과와 병합하고 정답과 대조한다.

사용법:
    python3 scripts/merge_llm_results.py --llm output/llm_input/llm_results_v2.json
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 수동 확정 정답 (rosdep 실제 키 확인 기준)
GROUND_TRUTH = {
    "micro_ros_agent": {
        "ecosystem": "ros",
        "normalized_name": "micro_ros_agent",
        "note": "rosdistro Humble 미등록. micro-ROS 별도 저장소에서 배포",
    },
    "python3-pycollada": {
        "ecosystem": "pip",
        "normalized_name": "pycollada",
        "note": "실제 rosdep 키는 python3-collada / python3-collada-pip",
    },
    "python3-opencv-contrib-python": {
        "ecosystem": "pip",
        "normalized_name": "opencv-contrib-python",
        "note": "실제 rosdep 키는 python-opencv-contrib-pip",
    },
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rule", default=str(ROOT / "output/llm_input/rule_results.json"))
    ap.add_argument("--llm", default=str(ROOT / "output/llm_input/llm_results_v2.json"))
    ap.add_argument("--out", default=str(ROOT / "experiments/generalization/classification_report.json"))
    args = ap.parse_args()

    rule = json.loads(Path(args.rule).read_text(encoding="utf-8"))
    llm_path = Path(args.llm)
    llm = json.loads(llm_path.read_text(encoding="utf-8")) if llm_path.exists() else []
    llm_by_key = {r["key"]: r for r in llm}

    merged = []
    stats = {"total": 0, "rule_only": 0, "llm_used": 0, "correct": 0,
             "wrong": 0, "no_truth": 0, "rule_would_be_wrong": 0, "llm_corrected": 0}

    for r in rule:
        key = r["key"]
        final = llm_by_key.get(key, r)
        truth = GROUND_TRUTH.get(key)

        entry = {
            "key": key,
            "dataset": r.get("dataset"),
            "rule_ecosystem": r["ecosystem"],
            "rule_confidence": r["confidence"],
            "final_ecosystem": final["ecosystem"],
            "final_name": final.get("normalized_name"),
            "final_confidence": final.get("confidence"),
            "method": final.get("method", "rule"),
            "prompt_version": final.get("prompt_version"),
            "reason": final.get("reason", ""),
        }

        stats["total"] += 1
        if key in llm_by_key:
            stats["llm_used"] += 1
        else:
            stats["rule_only"] += 1

        if truth:
            entry["truth_ecosystem"] = truth["ecosystem"]
            entry["truth_name"] = truth["normalized_name"]
            entry["truth_note"] = truth["note"]
            entry["correct"] = final["ecosystem"] == truth["ecosystem"]

            if entry["correct"]:
                stats["correct"] += 1
            else:
                stats["wrong"] += 1

            if r["ecosystem"] != truth["ecosystem"]:
                stats["rule_would_be_wrong"] += 1
                if entry["correct"]:
                    stats["llm_corrected"] += 1
        else:
            stats["no_truth"] += 1

        merged.append(entry)

    graded = stats["correct"] + stats["wrong"]
    stats["accuracy"] = round(stats["correct"] / graded, 4) if graded else None

    out = {"llm_source": str(llm_path.name), "stats": stats, "results": merged}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"=== 분류 결과 ({stats['total']}건, LLM: {llm_path.name}) ===")
    for e in merged:
        mark = ("  OK" if e["correct"] else "  X") if "correct" in e else ""
        print(f"{e['key']:32s} {e['rule_ecosystem']:6s} -> {e['final_ecosystem']:6s} "
              f"/ {e['final_name']}{mark}")

    print(f"\n규칙만: {stats['rule_only']}   LLM 사용: {stats['llm_used']}")
    if stats["accuracy"] is not None:
        print(f"정확도: {stats['correct']}/{graded} = {stats['accuracy']:.1%}")
    print(f"규칙이 틀렸을 항목: {stats['rule_would_be_wrong']}   "
          f"그중 LLM이 교정: {stats['llm_corrected']}")
    print(f"\n저장: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
