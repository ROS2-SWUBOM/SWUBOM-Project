#!/usr/bin/env python3
"""
scripts/extract_static_interfaces.py

stage2 의 Python 소스에서 ROS interface(publisher/subscriber/service/action)를 정적
추출해 runtime_graph.json 을 만든다(문서 #12 보완, 노드 실행 불필요).

runtime_graph_collector(라이브 스냅샷)의 '정적' 짝. C++ 노드는 소스 미포함이라 제한적.

사용법:
    python scripts/extract_static_interfaces.py \
        --stage2 output/stage2_metadata.json \
        --output output/static_interface_graph.json
    # 그 뒤 Stage 5 를 hybrid 로:
    #   python scripts/run_stage5.py --mode hybrid --runtime-graph output/static_interface_graph.json ...
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ros2_sbom.collectors.static_ros_interface_extractor import (
    extract_static_graph, merge_into_stage2,
)
from ros2_sbom.collectors.cpp_ros_interface_extractor import (
    extract_static_graph_cpp, merge_cpp_into_stage2,
)

_IFACE_KEYS = ("publishers", "subscribers", "services", "service_clients",
               "action_servers", "action_clients")


def _count_ifaces(graph: dict) -> int:
    return sum(len(n.get(k, [])) for n in graph["nodes"] for k in _IFACE_KEYS)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Statically extract ROS interfaces from stage2 sources (Python + optional C++).")
    parser.add_argument("--stage2", type=Path, default=PROJECT_ROOT / "output" / "stage2_metadata.json")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "output" / "static_interface_graph.json")
    parser.add_argument("--src-root", type=Path, default=None,
                        help="C++ 소스 루트(예: ~/ros2_ws/src/navigation2). 주면 C++ 인터페이스도 추출.")
    parser.add_argument("--emit-stage2", type=Path, default=None,
                        help="인터페이스를 runtime_surface 에 병합한 stage2 를 이 경로로 출력 "
                             "(run_stage5 --stage2 로 그대로 사용). Python+C++ 병합.")
    args = parser.parse_args(argv)

    stage2 = json.loads(args.stage2.read_text(encoding="utf-8"))

    # (1) 그래프 산출: Python + (옵션)C++ 노드
    graph = extract_static_graph(stage2)
    py_nodes = len(graph["nodes"])
    py_ifaces = _count_ifaces(graph)
    cpp_nodes = cpp_ifaces = 0
    if args.src_root is not None:
        cpp_graph = extract_static_graph_cpp(stage2, args.src_root)
        cpp_nodes = len(cpp_graph["nodes"])
        cpp_ifaces = _count_ifaces(cpp_graph)
        graph["nodes"].extend(cpp_graph["nodes"])
        graph["source"] = "static_source_call+cpp"

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(graph, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"정적 interface 추출: {len(graph['nodes'])} nodes, {_count_ifaces(graph)} interfaces -> {args.output}")
    print(f"  - Python: {py_nodes} nodes / {py_ifaces} ifaces")
    if args.src_root is not None:
        print(f"  - C++   : {cpp_nodes} nodes / {cpp_ifaces} ifaces (src={args.src_root})")
    if not graph["nodes"]:
        print("  ! 추출 0 — 노드가 없거나 인터페이스 이름이 리터럴이 아님.")

    # (2) 옵션: 병합된 stage2 출력 → run_stage5 가 --stage2 로 바로 소비(재희 코드 무수정)
    if args.emit_stage2 is not None:
        enriched = merge_into_stage2(stage2)
        if args.src_root is not None:
            enriched = merge_cpp_into_stage2(enriched, args.src_root)
        args.emit_stage2.parent.mkdir(parents=True, exist_ok=True)
        args.emit_stage2.write_text(json.dumps(enriched, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        n_pkg = sum(1 for p in enriched.get("packages", [])
                    if (p.get("runtime_surface", {}) or {}).get("published_topics")
                    or (p.get("runtime_surface", {}) or {}).get("subscriptions"))
        print(f"병합 stage2 출력: {n_pkg} pkg 에 소스근거 인터페이스 -> {args.emit_stage2}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
