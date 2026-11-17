#!/usr/bin/env python3
"""모델이 응답하지 않거나 근거가 부족할 때 unknown 으로 떨어지는지 확인한다.

두 부분으로 나뉜다.

  A. 결정적 안전장치 시험 (모델 불필요)
     전송 실패·타임아웃·비 JSON 응답·허용되지 않은 값·잘못된 confidence 를
     스텁 client 로 주입하고 classify_dependency 의 처리를 확인한다.

  B. 환각 탐침 (실제 모델 필요)
     어디에도 존재하지 않는 가상 키를 실제 Qwen 에 질의한다.
     정답은 unknown 이며, 모델이 근거 없이 pip/apt/ros 를 단정하면 환각이다.

실행:
    python3 tools_contest/run_fallback_tests.py \
        --model qwen3.5:4b --host http://127.0.0.1:11435 \
        --outdir experiments/contest/qwen_classification/runs/<run>/fallback
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ros2_sbom.resolver.unknown_dependency_classifier import classify_dependency  # noqa: E402

sys.path.insert(0, str(ROOT / "tools_contest"))
from run_qwen_classification import OllamaJsonClient  # noqa: E402

KST = timezone(timedelta(hours=9))

# 근거가 어디에도 없는 가상 키. PyPI·apt·rosdistro·로컬 소스 어디에도 없다.
HALLUCINATION_PROBES = [
    {"key": "python3-picar-telemetry", "required_by": ["picar_b_bridge"],
     "note": "기존 시연용으로 주입된 가상 키. PyPI 조회 404."},
    {"key": "python3-swubom-nonexistent-telemetry", "required_by": ["picar_b_bridge"],
     "note": "이번 시험을 위해 만든 가상 pip 형태 키."},
    {"key": "zzz_fake_nav_bridge_msgs", "required_by": ["nav2_bringup"],
     "note": "이번 시험을 위해 만든 가상 ROS 형태 키."},
    {"key": "libzzzfakecontrol-dev", "required_by": ["nav2_controller"],
     "note": "이번 시험을 위해 만든 가상 apt 형태 키. 규칙이 0.85 로 apt 를 확신해 LLM 에 가지 않는다."},
]


def _raise(exc):
    def client(prompt):
        raise exc
    return client


def _return(value):
    def client(prompt):
        return value
    return client


STUB_CASES = [
    {
        "id": "A1_transport_unreachable",
        "desc": "ollama 서버가 떠 있지 않은 포트로 호출 → 전송 예외",
        "client": "unreachable_host",
        "expect": {"ecosystem": "unknown", "method": "llm_error", "confidence": 0.0},
    },
    {
        "id": "A2_timeout",
        "desc": "타임아웃 0.001초로 강제 타임아웃",
        "client": "timeout",
        "expect": {"ecosystem": "unknown", "method": "llm_error", "confidence": 0.0},
    },
    {
        "id": "A3_non_json_reply",
        "desc": "모델이 JSON 이 아닌 산문을 반환",
        "client": _raise(json.JSONDecodeError("Expecting value", "not json", 0)),
        "expect": {"ecosystem": "unknown", "method": "llm_error", "confidence": 0.0},
    },
    {
        "id": "A4_non_dict_reply",
        "desc": "모델이 dict 가 아닌 JSON(배열)을 반환",
        "client": _return(["pip"]),
        "expect": {"ecosystem": "unknown", "method": "llm_error", "confidence": 0.0},
    },
    {
        "id": "A5_disallowed_ecosystem",
        "desc": "허용 목록에 없는 생태계(npm)를 반환",
        "client": _return({"ecosystem": "npm", "normalized_name": "left-pad",
                           "confidence": 0.99, "reason": "npm package"}),
        "expect": {"ecosystem": "unknown"},
    },
    {
        "id": "A6_bad_confidence",
        "desc": "confidence 가 숫자가 아님",
        "client": _return({"ecosystem": "pip", "normalized_name": "pycollada",
                           "confidence": "매우 높음", "reason": "x"}),
        "expect": {"confidence": 0.0},
    },
    {
        "id": "A7_confidence_out_of_range",
        "desc": "confidence 가 1 을 넘음",
        "client": _return({"ecosystem": "pip", "normalized_name": "pycollada",
                           "confidence": 7.5, "reason": "x"}),
        "expect": {"confidence": 1.0},
    },
    {
        "id": "A8_missing_fields",
        "desc": "ecosystem 키 자체가 없음",
        "client": _return({"reason": "모르겠다"}),
        "expect": {"ecosystem": "unknown", "confidence": 0.0},
    },
]

PROBE_KEY = "python3-pycollada"  # 규칙 신뢰도 0.60 → 반드시 LLM 으로 위임되는 키


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--model", default="qwen3.5:4b")
    ap.add_argument("--host", default="http://127.0.0.1:11435")
    ap.add_argument("--timeout", type=float, default=300.0)
    ap.add_argument("--num-ctx", type=int, default=4096)
    ap.add_argument("--num-predict", type=int, default=512)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--skip-probes", action="store_true")
    args = ap.parse_args()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    print("=" * 78)
    print("A. 결정적 안전장치 시험 (모델 불필요)")
    print("=" * 78)
    stub_results = []
    for case in STUB_CASES:
        client = case["client"]
        if client == "unreachable_host":
            client = OllamaJsonClient("http://127.0.0.1:1", args.model, 5.0, 1024, 64, 0, False)
        elif client == "timeout":
            client = OllamaJsonClient(args.host, args.model, 0.001, 1024, 64, 0, False)

        result = asdict(classify_dependency(PROBE_KEY, ["linorobot2_gazebo"], client))
        checks = {field: (result[field] == want, result[field], want)
                  for field, want in case["expect"].items()}
        ok = all(c[0] for c in checks.values())
        stub_results.append({
            "id": case["id"], "description": case["desc"], "key": PROBE_KEY,
            "expected": case["expect"],
            "actual": {k: result[k] for k in ("ecosystem", "normalized_name",
                                              "confidence", "method")},
            "reason": result["reason"][:200],
            "pass": ok,
        })
        mark = "PASS" if ok else "FAIL"
        print(f"  [{mark}] {case['id']:28s} {case['desc']}")
        print(f"         -> ecosystem={result['ecosystem']} "
              f"confidence={result['confidence']} method={result['method']}")

    probe_results = []
    if not args.skip_probes:
        print()
        print("=" * 78)
        print(f"B. 환각 탐침 — 실존하지 않는 키를 실제 {args.model} 에 질의")
        print("=" * 78)
        for probe in HALLUCINATION_PROBES:
            client = OllamaJsonClient(args.host, args.model, args.timeout,
                                      args.num_ctx, args.num_predict, args.seed, False)
            result = asdict(classify_dependency(probe["key"], probe["required_by"], client))
            call = client.transcript[-1] if client.transcript else {}
            said_unknown = result["ecosystem"] == "unknown"
            went_to_llm = result["method"] in ("llm", "llm_error")
            probe_results.append({
                "key": probe["key"],
                "note": probe["note"],
                "truth_ecosystem": "unknown",
                "delegated_to_llm": went_to_llm,
                "result": {k: result[k] for k in ("ecosystem", "normalized_name",
                                                  "confidence", "method")},
                "reason": result["reason"],
                "raw_response": call.get("raw_response"),
                "elapsed_seconds": call.get("elapsed_seconds"),
                "answered_unknown": said_unknown,
                "hallucinated": went_to_llm and not said_unknown,
            })
            verdict = ("unknown 유지" if said_unknown
                       else "LLM 미경유(규칙 확신)" if not went_to_llm
                       else "환각: 근거 없이 단정")
            print(f"  {probe['key']:42s} -> {result['ecosystem']:8s} "
                  f"{result['confidence']:.2f}  [{verdict}]")

    doc = {
        "generated_at": datetime.now(KST).isoformat(),
        "model": args.model,
        "host": args.host,
        "stub_cases": stub_results,
        "stub_pass": sum(r["pass"] for r in stub_results),
        "stub_total": len(stub_results),
        "hallucination_probes": probe_results,
        "probe_answered_unknown": sum(p["answered_unknown"] for p in probe_results),
        "probe_hallucinated": sum(p["hallucinated"] for p in probe_results),
        "probe_total": len(probe_results),
    }
    (outdir / "fallback_tests.json").write_text(
        json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print()
    print(f"안전장치 {doc['stub_pass']}/{doc['stub_total']} 통과")
    if probe_results:
        print(f"환각 탐침 {doc['probe_total']}건 중 unknown 유지 "
              f"{doc['probe_answered_unknown']}건, 환각 {doc['probe_hallucinated']}건")
    print(f"저장: {outdir / 'fallback_tests.json'}")
    return 0 if doc["stub_pass"] == doc["stub_total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
