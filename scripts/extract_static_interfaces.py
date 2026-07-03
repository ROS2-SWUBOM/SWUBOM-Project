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

from ros2_sbom.collectors.static_ros_interface_extractor import extract_static_graph


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Statically extract ROS interfaces from stage2 Python sources.")
    parser.add_argument("--stage2", type=Path, default=PROJECT_ROOT / "output" / "stage2_metadata.json")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "output" / "static_interface_graph.json")
    args = parser.parse_args(argv)

    stage2 = json.loads(args.stage2.read_text(encoding="utf-8"))
    graph = extract_static_graph(stage2)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(graph, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    ifaces = sum(
        len(n[k]) for n in graph["nodes"]
        for k in ("publishers", "subscribers", "services", "service_clients",
                  "action_servers", "action_clients")
    )
    print(f"정적 interface 추출: {len(graph['nodes'])} nodes, {ifaces} interfaces -> {args.output}")
    if not graph["nodes"]:
        print("  ! 추출 0 — Python 노드가 없거나(C++ 중심) 인터페이스 이름이 리터럴이 아님.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
