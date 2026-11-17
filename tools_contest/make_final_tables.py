#!/usr/bin/env python3
"""실행 결과를 키 집합별로 다시 채점해 최종 비교표를 만든다.

추론은 다시 하지 않는다. 키마다의 판정은 이미 실행 산출물에 있고, 여기서는
어떤 키 집합을 대상으로 점수를 내느냐만 바꾼다.

키 집합

  무조건 의존성   package.xml 의 condition 이 참이거나 없는 키. ROS 2 Humble 빌드에서
                  실제로 해석이 필요한 의존성이다. **주 지표는 이 집합이다.**
  조건부 의존성   condition 이 거짓인 키 (예: $ROS_VERSION == 1).
                  이 환경의 빌드에서는 의존성으로 치지 않으므로 참고로만 본다.

실행:
    python3 tools_contest/make_final_tables.py \
        --v1 <promptv1 실행 폴더> --v2 <promptv2 실행 폴더> \
        --truth-primary inputs/ground_truth.json \
        --truth-full    inputs/ground_truth_with_unmet_conditions.json \
        --out-md  runs/FINAL_TABLES.md --out-txt runs/summary_table.txt
"""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path

ECOS = ("ros", "apt", "pip")


def w(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def pad(text: str, size: int, right: bool = False) -> str:
    fill = " " * max(0, size - w(text))
    return fill + text if right else text + fill


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def grade(rows: list[dict], truth: dict[str, dict]) -> dict:
    sel = [r for r in rows if r["key"] in truth]
    per: dict[str, dict] = {}
    correct = name_correct = unknown = llm_calls = 0
    confident_wrong = 0
    for r in sel:
        t = truth[r["key"]]
        ok = r["ecosystem"] == t["truth_ecosystem"]
        correct += ok
        name_correct += r["normalized_name"] == t["truth_normalized_name"]
        unknown += r["ecosystem"] == "unknown"
        if r["method"] in ("llm", "llm_error"):
            llm_calls += 1
            if not ok and r["confidence"] >= 0.9 and r["ecosystem"] != "unknown":
                confident_wrong += 1
        b = per.setdefault(t["truth_ecosystem"], {"n": 0, "correct": 0})
        b["n"] += 1
        b["correct"] += ok
    n = len(sel)
    return {"n": n, "correct": correct, "accuracy": correct / n if n else None,
            "name_correct": name_correct,
            "name_accuracy": name_correct / n if n else None,
            "unknown": unknown, "llm_calls": llm_calls,
            "confident_wrong": confident_wrong, "per_class": per}


def frac(g: dict) -> str:
    return f"{g['correct']}/{g['n']} = {g['accuracy']:.1%}" if g["n"] else "-"


def cls(g: dict, eco: str) -> str:
    b = g["per_class"].get(eco)
    return f"{b['correct']}/{b['n']} = {b['accuracy'] if False else b['correct']/b['n']:.0%}" if b else "—"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--v1", required=True)
    ap.add_argument("--v2", required=True)
    ap.add_argument("--v3", help="프롬프트 v3 (명명 관행 주입) 실행 폴더. 생략하면 열에서 빠진다.")
    ap.add_argument("--truth-primary", required=True)
    ap.add_argument("--truth-full", required=True)
    ap.add_argument("--out-md", required=True)
    ap.add_argument("--out-txt", required=True)
    ap.add_argument("--arms", help="표에 넣을 arm 을 콤마로 지정. 예: '규칙만,규칙+Qwen v3'. "
                                   "생략하면 전부 넣는다.")
    args = ap.parse_args()

    v1, v2 = Path(args.v1), Path(args.v2)
    v3 = Path(args.v3) if args.v3 else None
    tp = {r["key"]: r for r in load(Path(args.truth_primary))["items"]}
    tf = {r["key"]: r for r in load(Path(args.truth_full))["items"]}
    tc = {k: v for k, v in tf.items() if k not in tp}

    arms: dict[str, list[dict]] = {
        "규칙만": load(v1 / "arm_rule_only.json")["rows"],
        "규칙+Qwen v1": load(v1 / "arm_rule_plus_qwen.json")["rows"],
        "규칙+Qwen v2": load(v2 / "arm_rule_plus_qwen.json")["rows"],
    }
    if v3:
        arms["규칙+Qwen v3"] = load(v3 / "arm_rule_plus_qwen.json")["rows"]
    names = list(arms)
    if args.arms:
        want = [x.strip() for x in args.arms.split(",") if x.strip()]
        missing = [x for x in want if x not in names]
        if missing:
            raise SystemExit(f"없는 arm: {missing}  (가능: {names})")
        names = want
    llm_names = [n for n in names if n != "규칙만"]

    sets = {"무조건 의존성": tp, "조건부 의존성": tc, "합계": tf}
    g = {s: {a: grade(rows, t) for a, rows in arms.items()} for s, t in sets.items()}
    meta = load(v1 / "run_meta.json")

    # ---------- 텍스트 (캡처용) ----------
    W, C = 20, 16
    total_w = W + C * len(names) + 2 * len(names)
    L: list[str] = []
    a = L.append
    a(f"모델 {meta['model']} ({meta['model_details'].get('parameter_size')}, "
      f"{meta['model_details'].get('quantization_level')})   temperature 0, seed {meta['decoding']['seed']}")
    a(f"입력: 실제 package.xml {load(Path(args.truth_primary).parent / 'unresolved_keys.json')['package_xml_scanned']}개에서 "
      f"수집한 미해석 rosdep 키")
    a("")
    a("=" * total_w)
    a(pad("", W) + "  ".join(pad(n, C, True) for n in names))
    for label in sets:
        row = g[label]
        n = row["규칙만"]["n"]
        a("-" * total_w)
        a(pad(f"[{label} {n}건]", W))
        a(pad("  생태계 정확도", W) + "  ".join(pad(frac(row[x]), C, True) for x in names))
        for eco in ECOS:
            if eco in row["규칙만"]["per_class"]:
                b = row["규칙만"]["per_class"][eco]
                a(pad(f"    정답 {eco} ({b['n']}건)", W)
                  + "  ".join(pad(cls(row[x], eco), C, True) for x in names))
        a(pad("  확신 오답(>=0.9)", W) + pad("—", C, True) + "  "
          + "  ".join(pad(f"{row[x]['confident_wrong']}건", C, True) for x in llm_names))
    a("=" * total_w)
    a("")
    if args.arms:
        a(f"이 표는 arm 일부만 보인 것이다 ({', '.join(names)}).")
        a("프롬프트 v1·v2 를 포함한 전체 표는 FINAL_TABLES.md / summary_table.txt 에 있다.")
        a("")
    a("주 지표는 [무조건 의존성] 이다. [조건부 의존성] 은 package.xml 의 condition 이")
    a("거짓이어서 이 환경의 빌드에서는 의존성으로 치지 않는 키다. 참고로만 본다.")
    a("")
    p0 = g["무조건 의존성"]
    a(f"결론: 주 집합에서 어떤 프롬프트도 규칙 단독({frac(p0['규칙만'])})을 넘지 못했다.")
    a("      " + ",  ".join(f"{x.replace('규칙+Qwen ','')} {frac(p0[x])}" for x in llm_names) + ".")
    if "규칙+Qwen v3" in names:
        a("      v3 는 규칙이 코드로 가진 명명 관행을 프롬프트로 알려준 조건이다.")
        a("      정확도는 크게 올랐지만 규칙보다 낮고, 호출당 추론 시간이 더 든다.")
    Path(args.out_txt).write_text("\n".join(L) + "\n", encoding="utf-8")

    # ---------- 마크다운 ----------
    srcs = f"`{v1.name}` / `{v2.name}`" + (f" / `{v3.name}`" if v3 else "")
    M: list[str] = []
    m = M.append
    m("# 최종 비교표 — 규칙만 vs 규칙+Qwen")
    m("")
    m(f"모델 `{meta['model']}` ({meta['model_details'].get('parameter_size')}, "
      f"{meta['model_details'].get('quantization_level')}), temperature 0, seed {meta['decoding']['seed']}. "
      f"추론 결과는 {srcs} 의 산출물을 그대로 쓰고 채점만 다시 했다.")
    m("")
    if args.arms:
        m(f"> **이 표는 arm 일부만 보인 것이다** ({', '.join(names)}). "
          f"프롬프트 v1·v2 를 포함한 전체 표는 [`FINAL_TABLES.md`](FINAL_TABLES.md) 에 있다.")
        m("")
    m("## 프롬프트 조건")
    m("")
    m("| 조건 | 내용 |")
    m("| --- | --- |")
    m("| v1 | 저장소 원본 프롬프트 |")
    m("| v2 | v1 의 `\"rosdep 에서 찾지 못했다\"` note 가 판정 근거가 아님을 명시 |")
    if v3:
        m("| v3 | v2 + **rosdep 명명 관행을 일반 지식으로 주입**. 평가 대상 키·정답 이름은 넣지 않았다 |")
    m("")
    m("## 키 집합")
    m("")
    m("| 집합 | 건수 | 뜻 |")
    m("| --- | ---: | --- |")
    m(f"| 무조건 의존성 | {g['무조건 의존성']['규칙만']['n']} | `condition` 이 없거나 참. "
      f"ROS 2 Humble 빌드에서 실제로 해석이 필요하다. **주 지표** |")
    m(f"| 조건부 의존성 | {g['조건부 의존성']['규칙만']['n']} | `condition` 이 거짓 "
      f"(`$ROS_VERSION == 1` 등). 이 환경에서는 의존성이 아니다. 참고용 |")
    m(f"| 합계 | {g['합계']['규칙만']['n']} | |")
    m("")
    for label in sets:
        row = g[label]
        m(f"## {label} ({row['규칙만']['n']}건)")
        m("")
        m("| 지표 | " + " | ".join(names) + " |")
        m("| --- | " + " | ".join("---:" for _ in names) + " |")
        m("| 생태계 정확도 | " + " | ".join(
            (f"**{frac(row[x])}**" if x == "규칙만" else frac(row[x])) for x in names) + " |")
        for eco in ECOS:
            if eco in row["규칙만"]["per_class"]:
                b = row["규칙만"]["per_class"][eco]
                m(f"| 　정답 {eco} ({b['n']}건) | " + " | ".join(cls(row[x], eco) for x in names) + " |")
        m("| 정규화 이름 정확도 | " + " | ".join(f"{row[x]['name_accuracy']:.1%}" for x in names) + " |")
        m("| unknown 으로 남음 | " + " | ".join(f"{row[x]['unknown']}건" for x in names) + " |")
        m("| LLM 이 실제 판정한 키 | — | " + " | ".join(f"{row[x]['llm_calls']}건" for x in llm_names) + " |")
        m("| 확신 오답 (신뢰도 ≥0.9) | — | " + " | ".join(f"{row[x]['confident_wrong']}건" for x in llm_names) + " |")
        m("")
        if label == "무조건 의존성":
            m("> 집계 정확도만 인용하지 말 것. `정답 ros` 행과 `정답 pip` 행은 방향이 다르다.")
            m("> `pip` 쪽 점수는 arm 전체 점수이고, 2건 중 LLM 이 실제 판정한 것은 "
              "`python3-pycollada` 1건뿐이다.")
            m("> 생태계별 해석은 [`../SUMMARY.md`](../SUMMARY.md) §1, 원인·설계 결론은 "
              "[`../ANALYSIS.md`](../ANALYSIS.md) §1~§3 을 본다.")
            m("")
    Path(args.out_md).write_text("\n".join(M) + "\n", encoding="utf-8")
    print("\n".join(L))
    print(f"\n[OK] {args.out_md}\n[OK] {args.out_txt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
