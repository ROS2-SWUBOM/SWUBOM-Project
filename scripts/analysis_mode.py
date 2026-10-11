#!/usr/bin/env python3
"""Stage 5 결과의 analysis_mode 를 정의서 D3 기준으로 다시 판정한다 (4분류).

    static_metadata_only    패키지 메타데이터만 (정적 인터페이스 근거 없음)
    static_source_enriched  소스 추출 근거(source_call 등)가 있음, 런타임 관측 없음
    runtime_observed_only   런타임 관측은 있으나 정적 인터페이스 근거가 없음
    hybrid_static_runtime   ① runtime_nodes_observed > 0
                            ② 정적 인터페이스 근거 엣지 > 0
                            ③ 같은 워크스페이스 + 해시 연결 (stage2_sha256, runtime_graph_sha256 기록,
                               --runtime-graph 를 주면 그 파일 해시와 일치)
                            셋 다일 때만

run_stage5.py 와 공유하는 판정 함수이며, 독립 CLI로 기존 보고서의 라벨도 검증한다.
이전 static/runtime/hybrid 라벨과 네 분류 라벨을 모두 읽는다.

    python3 scripts/analysis_mode.py output/picar-b/stage5_impact_idle.json \
        --runtime-graph output/picar_runtime_graph_idle.json

종료 코드: 0 = 보고값과 판정값 일치, 2 = 불일치 (CI 에서 쓸 수 있게).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

MODES = ("static_metadata_only", "static_source_enriched",
         "runtime_observed_only", "hybrid_static_runtime")
# 보고서에 지금 찍히는 짧은 이름 → 4분류 중 무엇을 주장하는지
LEGACY = {"static": None, "runtime": "runtime_observed_only", "hybrid": "hybrid_static_runtime"}


def sha256_of(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def classify(report: dict, runtime_graph: dict | None = None,
             runtime_graph_sha: str | None = None) -> dict:
    cov = report.get("coverage") or {}
    prov = report.get("input_provenance") or {}
    reasons: list[str] = []

    runtime_nodes = int(cov.get("runtime_nodes_observed") or 0)
    # 런타임 입력이 사실은 정적 추출 그래프인 경우(과거 버그) — 관측 0 으로 본다
    if runtime_graph is not None:
        src = str(runtime_graph.get("source") or "")
        if src.startswith("static"):
            reasons.append(f"--runtime-graph 의 source='{src}' → 런타임 관측이 아니라 정적 추출 결과")
            runtime_nodes = 0

    source_edges = int(cov.get("source_call_interface_edges") or 0) + int(cov.get("type_inferred_interface_edges") or 0)
    inferred_edges = int(cov.get("inferred_interface_edges") or 0)
    explicit_edges = int(cov.get("explicit_interface_edges") or 0)
    # 런타임이 있으면 explicit 인터페이스 엣지는 런타임 관측에서 온 것이므로 정적 근거로 세지 않는다.
    static_iface = source_edges + inferred_edges + (explicit_edges if runtime_nodes == 0 else 0)

    linked = bool(prov.get("stage2_sha256")) and bool(prov.get("runtime_graph_sha256"))
    if runtime_graph_sha and prov.get("runtime_graph_sha256") and runtime_graph_sha != prov["runtime_graph_sha256"]:
        linked = False
        reasons.append("runtime_graph_sha256 이 보고서 기록과 다름 → 다른 캡처를 붙였을 가능성")

    if runtime_nodes > 0 and static_iface > 0 and linked:
        mode = "hybrid_static_runtime"
    elif runtime_nodes > 0:
        mode = "runtime_observed_only"
        if static_iface == 0:
            reasons.append("정적 인터페이스 근거 엣지 0 (source_call·inferred·type_inferred 모두 0) → hybrid 조건 ② 미충족")
        if not linked:
            reasons.append("해시 연결 없음 → hybrid 조건 ③ 미충족")
    elif source_edges > 0:
        mode = "static_source_enriched"
        reasons.append("runtime_nodes_observed = 0 → hybrid 조건 ① 미충족")
    else:
        mode = "static_metadata_only"
        reasons.append("runtime_nodes_observed = 0, 소스 추출 근거 0")

    reported = report.get("analysis_mode")
    claimed = LEGACY.get(reported, reported)
    return {
        "reported_analysis_mode": reported,
        "recommended_analysis_mode": mode,
        "consistent": claimed == mode or (reported == "static" and mode.startswith("static_")),
        "runtime_nodes_observed": runtime_nodes,
        "static_interface_evidence_edges": static_iface,
        "provenance_linked": linked,
        "reasons": reasons,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage5_report", type=Path)
    ap.add_argument("--runtime-graph", type=Path, help="Stage 5 에 넣었던 --runtime-graph 파일 (해시·source 확인)")
    a = ap.parse_args(argv)
    report = json.loads(a.stage5_report.read_text(encoding="utf-8"))
    rg = json.loads(a.runtime_graph.read_text(encoding="utf-8")) if a.runtime_graph else None
    res = classify(report, rg, sha256_of(a.runtime_graph) if a.runtime_graph else None)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["consistent"] else 2


if __name__ == "__main__":
    sys.exit(main())
