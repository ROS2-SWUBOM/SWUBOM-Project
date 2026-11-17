#!/usr/bin/env python3
"""세 열 비교표(규칙만 / 규칙+Qwen v1 / 규칙+Qwen v2)를 텍스트로 만든다.

수치는 전부 실행 산출물 JSON 에서 읽는다. 손으로 적는 값이 없다.

실행:
    python3 tools_contest/make_summary_table.py \
        --v1 experiments/contest/qwen_classification/runs/20261117_qwen35_4b_promptv1 \
        --v2 experiments/contest/qwen_classification/runs/20261117_qwen35_4b_promptv2 \
        --out experiments/contest/qwen_classification/runs/summary_table.txt
"""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path


def width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def pad(text: str, size: int, align: str = "<") -> str:
    space = " " * max(0, size - width(text))
    return text + space if align == "<" else space + text


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--v1", required=True)
    ap.add_argument("--v2", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    v1 = Path(args.v1)
    v2 = Path(args.v2)
    load = lambda p: json.loads(p.read_text(encoding="utf-8"))
    rule = load(v1 / "arm_rule_only.json")
    arms = {"v1": load(v1 / "arm_rule_plus_qwen.json"),
            "v2": load(v2 / "arm_rule_plus_qwen.json")}
    meta = load(v1 / "run_meta.json")

    def klass(doc, eco):
        b = doc["per_truth_class"].get(eco)
        return f"{b['correct']}/{b['n']} = {b['accuracy']:.0%}" if b else "-"

    def total(doc):
        s = doc["stats"]
        return f"{s['correct_ecosystem']}/{s['graded']} = {s['ecosystem_accuracy']:.1%}"

    def confident_wrong(doc):
        return sum(1 for r in doc["rows"]
                   if r["method"] == "llm" and not r["correct"]
                   and r["confidence"] >= 0.9 and r["ecosystem"] != "unknown")

    W, C = 20, 16
    rows: list[str] = []
    add = rows.append
    add(f"모델 {meta['model']} ({meta['model_details'].get('parameter_size')}, "
        f"{meta['model_details'].get('quantization_level')})   "
        f"temperature 0, seed {meta['decoding']['seed']}")
    add(f"입력 {rule['stats']['total']}건 — 실제 package.xml 에서 수집한 미해석 rosdep 키")
    add("")
    add("=" * (W + C * 3 + 6))
    add(pad("", W) + pad("규칙만", C, ">") + "  " + pad("규칙+Qwen v1", C, ">")
        + "  " + pad("규칙+Qwen v2", C, ">"))
    add("-" * (W + C * 3 + 6))
    for eco in ("ros", "apt", "pip"):
        count = rule["per_truth_class"][eco]["n"]
        add(pad(f"정답 {eco} ({count}건)", W) + pad(klass(rule, eco), C, ">") + "  "
            + pad(klass(arms["v1"], eco), C, ">") + "  "
            + pad(klass(arms["v2"], eco), C, ">"))
    add("-" * (W + C * 3 + 6))
    add(pad("생태계 정확도", W) + pad(total(rule), C, ">") + "  "
        + pad(total(arms["v1"]), C, ">") + "  " + pad(total(arms["v2"]), C, ">"))
    add(pad("정규화 이름 정확도", W)
        + pad(f"{rule['stats']['normalized_name_accuracy']:.1%}", C, ">") + "  "
        + pad(f"{arms['v1']['stats']['normalized_name_accuracy']:.1%}", C, ">") + "  "
        + pad(f"{arms['v2']['stats']['normalized_name_accuracy']:.1%}", C, ">"))
    add(pad("unknown 으로 남음", W)
        + pad(f"{rule['stats']['answered_unknown']}건", C, ">") + "  "
        + pad(f"{arms['v1']['stats']['answered_unknown']}건", C, ">") + "  "
        + pad(f"{arms['v2']['stats']['answered_unknown']}건", C, ">"))
    add(pad("확신 오답 (>=0.9)", W) + pad("-", C, ">") + "  "
        + pad(f"{confident_wrong(arms['v1'])}건", C, ">") + "  "
        + pad(f"{confident_wrong(arms['v2'])}건", C, ">"))
    add("=" * (W + C * 3 + 6))
    add("")
    add("v1 = 저장소 원본 프롬프트, v2 = 'rosdep 에 없음' 을 판정 근거로 읽는 문제만 고친 수정본")
    add("")
    add(f"결론: 현재 구성에서 Qwen 보조는 규칙 단독({total(rule)})보다 정확하지 않다.")
    add(f"      v2 는 정확도를 올리지만 신뢰도 0.9 이상의 오답을 "
        f"{confident_wrong(arms['v2'])}건 새로 만든다.")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("\n".join(rows))
    print(f"\n[OK] {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
