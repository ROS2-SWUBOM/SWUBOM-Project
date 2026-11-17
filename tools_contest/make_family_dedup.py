#!/usr/bin/env python3
"""주 집합의 近중복 키를 계열(family)로 묶어 중복 보정 정확도를 낸다.

`ros2_control_demo_example_1..15` 처럼 뒤 숫자만 다른 키는 사실상 같은 패턴이다.
이들을 1건으로 세어, 표본 중복이 집계에 주는 영향을 분리한다. 재추론하지 않고
기존 arm 결과만 다시 집계한다.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

TRAIL_NUM = re.compile(r"_?\d+$")


def family(key: str) -> str:
    """뒤에 붙은 일련번호를 떼어 계열 이름을 만든다."""
    return TRAIL_NUM.sub("", key)


def load_rows(run: Path, arm: str) -> dict[str, dict]:
    data = json.loads((run / f"{arm}.json").read_text(encoding="utf-8"))
    return {r["key"]: r for r in data["rows"]}


def tally(rows: dict[str, dict], keys: list[str]) -> dict:
    fams: dict[str, list[str]] = {}
    for k in keys:
        fams.setdefault(family(k), []).append(k)

    reps = {f: min(ks) for f, ks in fams.items()}
    rep_ok = sum(1 for f, r in reps.items() if rows[r]["correct"])
    all_ok = sum(1 for f, ks in fams.items() if all(rows[k]["correct"] for k in ks))
    split = sorted(f for f, ks in fams.items() if len({rows[k]["correct"] for k in ks}) > 1)

    n = len(fams)
    return {
        "families": n,
        "correct_by_representative": rep_ok,
        "correct_requiring_all_members": all_ok,
        "accuracy_by_representative": round(rep_ok / n, 4) if n else None,
        "accuracy_requiring_all_members": round(all_ok / n, 4) if n else None,
        "families_with_internal_disagreement": split,
        "representative_choice_affects_result": bool(split),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, help="주 집합 입력 JSON (unresolved_keys.json)")
    ap.add_argument("--v1", required=True, type=Path, help="프롬프트 v1 실행 폴더")
    ap.add_argument("--v2", required=True, type=Path, help="프롬프트 v2 실행 폴더")
    ap.add_argument("--v3", type=Path, help="프롬프트 v3 실행 폴더 (선택)")
    ap.add_argument("--out", required=True, type=Path, help="결과 JSON 경로")
    a = ap.parse_args()

    keys = [i["key"] for i in json.loads(Path(a.input).read_text(encoding="utf-8"))["items"]]

    fams: dict[str, list[str]] = {}
    for k in keys:
        fams.setdefault(family(k), []).append(k)

    arms = {
        "rule_only": load_rows(a.v1, "arm_rule_only"),
        "rule_plus_qwen_v1": load_rows(a.v1, "arm_rule_plus_qwen"),
        "rule_plus_qwen_v2": load_rows(a.v2, "arm_rule_plus_qwen"),
    }
    if a.v3:
        arms["rule_plus_qwen_v3"] = load_rows(a.v3, "arm_rule_plus_qwen")

    out = {
        "purpose": "표본 중복(近중복 키)을 계열 1건으로 세어 보정한 정확도. 재추론 없이 재집계만 했다.",
        "input": a.input,
        "keys": len(keys),
        "families": len(fams),
        "family_members": {f: sorted(ks) for f, ks in sorted(fams.items())},
        "results": {name: tally(rows, keys) for name, rows in arms.items()},
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"키 {len(keys)}건 → 계열 {len(fams)}종")
    print(f"{'arm':20}{'원본 22건':>12}{'계열 8종':>12}")
    for name, rows in arms.items():
        raw = sum(1 for k in keys if rows[k]["correct"])
        t = out["results"][name]
        print(f"{name:20}{raw}/{len(keys)} = {100*raw/len(keys):5.1f}%"
              f"   {t['correct_by_representative']}/{t['families']} = "
              f"{100*t['accuracy_by_representative']:5.1f}%")
    bad = [n for n, t in out["results"].items() if t["representative_choice_affects_result"]]
    print(f"\n대표 키 선택이 결과를 바꾸는 arm: {bad or '없음'}")
    print(f"저장: {a.out}")


if __name__ == "__main__":
    main()
