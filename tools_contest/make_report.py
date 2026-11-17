#!/usr/bin/env python3
"""실행 결과를 한눈에 보는 표로 정리한다. 수치는 모두 실행 산출물에서 읽는다.

실행:
    python3 tools_contest/make_report.py --run experiments/contest/qwen_classification/runs/<run>
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def pct(numerator: int, denominator: int) -> str:
    return f"{numerator}/{denominator} = {numerator / denominator:.1%}" if denominator else "-"


def short(text: str | None, limit: int = 110) -> str:
    if not text:
        return ""
    text = " ".join(str(text).split())
    text = text.replace("|", "\\|")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", required=True)
    args = ap.parse_args()
    run = Path(args.run)

    meta = load(run / "run_meta.json")
    rule = load(run / "arm_rule_only.json")
    llm = load(run / "arm_rule_plus_qwen.json")
    flips = load(run / "flips.json")
    io_doc = load(run / "model_io.json")
    fallback_path = run / "fallback" / "fallback_tests.json"
    fallback = load(fallback_path) if fallback_path.exists() else None

    io_by_key = {}
    for call in io_doc["calls"]:
        prompt = call.get("prompt", "")
        marker = '"rosdep_key": "'
        if marker in prompt:
            key = prompt.split(marker, 1)[1].split('"', 1)[0]
            io_by_key[key] = call

    rule_by_key = {r["key"]: r for r in rule["rows"]}
    lines: list[str] = []
    add = lines.append

    suffix = f" (프롬프트 {meta['prompt_version']})" if meta.get("prompt_version") else ""
    add(f"# Qwen 패키지 분류 실행 결과 — {meta['model']}{suffix}")
    add("")
    add(f"실행 {meta['started_at']} ~ {meta['finished_at']} ({meta['wall_seconds']}초), "
        f"커밋 `{meta['machine']['git_commit']}`")
    add("")
    add("> **이 문서의 점수는 실행 당시 로드한 정답 파일 기준이다.** `package.xml` 의 "
        "`condition` 이 거짓이어서 ROS 2 Humble 빌드에서는 의존성으로 치지 않는 키가 "
        "섞여 있다. 키 집합을 나눈 최종 수치는 [`../FINAL_TABLES.md`](../FINAL_TABLES.md) "
        "를 봐야 한다. 여기서는 키마다의 입력·출력·근거(§4·§5)를 보면 된다.")
    add("")
    add("## 1. 실행 조건")
    add("")
    add("| 항목 | 값 |")
    add("| --- | --- |")
    details = meta.get("model_details", {})
    add(f"| 모델 | `{meta['model']}` ({details.get('parameter_size')}, "
        f"{details.get('quantization_level')}, {details.get('format')}) |")
    add(f"| 런타임 | ollama {meta['ollama_server_version']} @ {meta['ollama_host']} |")
    add(f"| 분류 코드 | `{meta['classifier']}` "
        f"(코드 수정 {'있음' if meta['classifier_modified'] else '없음'}) |")
    if meta.get("prompt_version"):
        add(f"| 프롬프트 | {meta['prompt_version']} — `{meta.get('prompt_source')}` |")
    add(f"| 규칙 신뢰도 임계값 | {meta['rule_confidence_threshold']} "
        f"(미만이면 LLM 위임) |")
    decoding = meta["decoding"]
    add(f"| 디코딩 | temperature {decoding['temperature']}, seed {decoding['seed']}, "
        f"num_ctx {decoding['num_ctx']}, num_predict {decoding['num_predict']}, "
        f"think {decoding['think']} |")
    add(f"| 장비 | {meta['machine']['platform']}, CPU {meta['machine']['cpu_count']}코어, "
        f"Python {meta['machine']['python']} |")
    add(f"| 입력 | `{meta['input_file']}` |")
    add(f"| 정답 | `{meta['truth_file']}` |")
    add("")

    add("## 2. 규칙만 vs 규칙+Qwen")
    add("")
    add("| 지표 | 규칙만 | 규칙 + Qwen |")
    add("| --- | ---: | ---: |")
    rs, ls = rule["stats"], llm["stats"]
    add(f"| 생태계 정확도 | {pct(rs['correct_ecosystem'], rs['graded'])} | "
        f"{pct(ls['correct_ecosystem'], ls['graded'])} |")
    add(f"| 정규화 이름 정확도 | {pct(rs['correct_name'], rs['graded'])} | "
        f"{pct(ls['correct_name'], ls['graded'])} |")
    add(f"| unknown 으로 남은 건수 | {rs['answered_unknown']} | {ls['answered_unknown']} |")
    add(f"| LLM 호출 실패(llm_error) | {rs['llm_error']} | {ls['llm_error']} |")
    add("")
    add("정답 생태계별 정확도")
    add("")
    add("| 정답 생태계 | 건수 | 규칙만 | 규칙 + Qwen |")
    add("| --- | ---: | ---: | ---: |")
    for eco in sorted(set(rule["per_truth_class"]) | set(llm["per_truth_class"])):
        r = rule["per_truth_class"].get(eco, {"n": 0, "correct": 0})
        l = llm["per_truth_class"].get(eco, {"n": 0, "correct": 0})
        add(f"| {eco} | {r['n'] or l['n']} | {pct(r['correct'], r['n'])} | "
            f"{pct(l['correct'], l['n'])} |")
    add("")
    add(f"전체 {rs['total']}건 중 규칙 신뢰도가 임계값에 못 미쳐 Qwen 에 위임된 키는 "
        f"**{meta['delegated_count']}건**이다.")
    add("")

    add("## 3. 판정이 달라진 키")
    add("")
    if flips:
        add("| 키 | 규칙만 | 규칙 + Qwen | 정답 | 방향 |")
        add("| --- | --- | --- | --- | --- |")
        for flip in flips:
            add(f"| `{flip['key']}` | {flip['rule']} | {flip['rule_llm']} | "
                f"{flip['truth']} | {flip['direction']} |")
    else:
        add("없음.")
    add("")

    add("## 4. 입력 → 모델 출력 → 정답")
    add("")
    add("`method` 가 `rule` 이면 규칙이 임계값을 넘어 Qwen 을 호출하지 않은 키다.")
    add("")
    add("| 키 | 요청한 패키지 | 규칙 | Qwen 출력 (생태계/이름/신뢰도) | 정답 | 일치 | 지연 |")
    add("| --- | --- | --- | --- | --- | :-: | ---: |")
    for row in llm["rows"]:
        key = row["key"]
        before = rule_by_key[key]
        call = io_by_key.get(key)
        if row["method"] in ("llm", "llm_error"):
            out = f"{row['ecosystem']} / `{row['normalized_name']}` / {row['confidence']:.2f}"
        else:
            out = "— (LLM 미호출)"
        latency = f"{call['elapsed_seconds']:.1f}s" if call and call.get("elapsed_seconds") else "—"
        mark = "O" if row.get("correct") else "X" if row.get("correct") is False else "?"
        add(f"| `{key}` | {short(', '.join(row['required_by']), 40)} | "
            f"{before['ecosystem']}@{before['confidence']:.2f} | {out} | "
            f"{row.get('truth_ecosystem')} / `{row.get('truth_normalized_name')}` | {mark} | {latency} |")
    add("")

    add("## 5. 모델이 제시한 근거")
    add("")
    add("| 키 | 판정 | 모델이 쓴 근거 |")
    add("| --- | --- | --- |")
    for row in llm["rows"]:
        if row["method"] not in ("llm", "llm_error"):
            continue
        add(f"| `{row['key']}` | {row['ecosystem']} | {short(row['reason'], 200)} |")
    add("")

    if fallback:
        add("## 6. 응답 실패·근거 부족 시 unknown 처리")
        add("")
        add(f"결정적 안전장치 **{fallback['stub_pass']}/{fallback['stub_total']} 통과**.")
        add("")
        add("| 시험 | 주입한 상황 | 기대 | 실제 | 판정 |")
        add("| --- | --- | --- | --- | :-: |")
        for case in fallback["stub_cases"]:
            actual = (f"{case['actual']['ecosystem']} / {case['actual']['confidence']} "
                      f"/ {case['actual']['method']}")
            expected = ", ".join(f"{k}={v}" for k, v in case["expected"].items())
            add(f"| `{case['id']}` | {case['description']} | {expected} | {actual} | "
                f"{'PASS' if case['pass'] else 'FAIL'} |")
        add("")
        if fallback["hallucination_probes"]:
            add(f"실존하지 않는 키 {fallback['probe_total']}건을 실제 모델에 질의한 결과: "
                f"unknown 유지 {fallback['probe_answered_unknown']}건, "
                f"근거 없이 단정(환각) {fallback['probe_hallucinated']}건.")
            add("")
            add("| 가상 키 | 결과 | 신뢰도 | 모델 근거 | 판정 |")
            add("| --- | --- | ---: | --- | :-: |")
            for probe in fallback["hallucination_probes"]:
                verdict = ("unknown 유지" if probe["answered_unknown"]
                           else "LLM 미경유" if not probe["delegated_to_llm"]
                           else "환각")
                add(f"| `{probe['key']}` | {probe['result']['ecosystem']} / "
                    f"`{probe['result']['normalized_name']}` | "
                    f"{probe['result']['confidence']:.2f} | "
                    f"{short(probe['reason'], 150)} | {verdict} |")
            add("")

    add("## 7. 산출물")
    add("")
    for name in ("run_meta.json", "arm_rule_only.json", "arm_rule_plus_qwen.json",
                 "model_io.json", "flips.json", "fallback/fallback_tests.json"):
        path = run / name
        if path.exists():
            add(f"- `{path.relative_to(run.parent.parent.parent.parent)}` "
                f"({path.stat().st_size:,} bytes)")
    add("")

    out_path = run / "COMPARISON.md"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[OK] {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
