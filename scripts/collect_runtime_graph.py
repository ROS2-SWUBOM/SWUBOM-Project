#!/usr/bin/env python3
"""
scripts/collect_runtime_graph.py

실행 중인 ROS 2 그래프(또는 저장된 `ros2 node info` 덤프)에서 runtime_graph.json 을
생성한다. Stage 5 의 --runtime-graph 입력(문서 #12 공백 보완)으로 쓴다.

로컬 ROS 2 환경에서만 실측 수집 가능. Colab 등에서는 이 파일(JSON)만 업로드해 쓴다.

사용법:
    # 실행 중인 그래프 스냅샷 (노드들이 떠 있어야 함)
    python scripts/collect_runtime_graph.py --output output/runtime_graph.json

    # node -> package 매핑을 주면 finding 패키지와 정확히 상관됨
    python scripts/collect_runtime_graph.py --package-map node_pkg.json --output out.json

    # 오프라인: 저장된 `ros2 node info` 덤프 디렉터리에서
    python scripts/collect_runtime_graph.py --from-dir dumps/ --output out.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ros2_sbom.collectors.runtime_graph_collector import (
    collect_from_dir,
    collect_live,
    save,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect a runtime ROS 2 graph snapshot.")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "output" / "runtime_graph.json")
    parser.add_argument("--from-dir", type=Path, default=None,
                        help="offline: `ros2 node info` 덤프(.txt) 디렉터리")
    parser.add_argument("--package-map", type=Path, default=None,
                        help="node명 -> package명 매핑 JSON (finding 상관용)")
    parser.add_argument("--keep-infra", action="store_true",
                        help="/parameter_events, /rosout 등 인프라 인터페이스도 포함")
    parser.add_argument("--coverage", choices=("partial", "complete"), default="partial",
                        help="capture completeness; partial prevents false verified-not-reachable results")
    parser.add_argument("--launch-profile", default=None,
                        help="launch profile used for this capture (for example navigation_launch)")
    parser.add_argument("--missing-component", action="append", default=[],
                        help="known component absent from this capture; repeatable")
    args = parser.parse_args(argv)

    package_map = None
    if args.package_map:
        package_map = json.loads(args.package_map.read_text(encoding="utf-8"))

    filter_infra = not args.keep_infra
    try:
        if args.from_dir:
            graph = collect_from_dir(args.from_dir, package_map=package_map, filter_infra=filter_infra)
        else:
            graph = collect_live(package_map=package_map, filter_infra=filter_infra)
    except FileNotFoundError:
        print("[ERROR] ros2 CLI 를 찾을 수 없습니다. ROS 2 환경을 source 했는지 확인하세요.")
        return 1
    except RuntimeError as exc:
        print(f"[ERROR] {exc}")
        return 1

    graph["capture"] = {
        "coverage": args.coverage,
        "launch_profile": args.launch_profile,
        "missing_components": args.missing_component,
    }
    save(graph, args.output)
    node_count = len(graph["nodes"])
    iface_count = sum(
        len(n[k]) for n in graph["nodes"]
        for k in ("publishers", "subscribers", "services", "service_clients",
                  "action_servers", "action_clients")
    )
    print(f"runtime_graph 생성: {node_count} nodes, {iface_count} interfaces -> {args.output}")
    if not package_map:
        print("  ! package 는 노드명 기반 best-effort. finding 상관이 필요하면 --package-map 사용.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
 