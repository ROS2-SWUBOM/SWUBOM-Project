#!/usr/bin/env python3
"""
experiments/stage5/compare_cpp_vs_runtime.py

Step 3(자동 검증) — C++ 정적 추출 결과를 '실행 중인 Nav2' 관측과 자동 대조해
precision/recall 을 산출한다(사람 라벨 불필요). 축2의 runtime ground-truth 검증.

정적 추출(우리) vs runtime 관측(oracle):
  - 우리 E = extract_static_graph_cpp 로 뽑은 인터페이스 base-name 집합
  - runtime R = 실행 중 Nav2 의 ros2 topic/service/action list (인프라 토픽 제외)
  - precision = |E ∩ R| / |E|   (우리가 뽑은 것 중 진짜 %) ← 강한 지표
  - recall    = |E ∩ R| / |R'|  (R' = 소스 귀속 가능한 runtime 인터페이스)

정직한 caveat:
  - runtime R 에는 /tf, /clock, 시뮬 토픽 등 소스에 없는 것도 포함 → 전체 R 대비
    recall 은 하한(과소평가). E\R, R\E 를 같이 출력해 사람이 확인 가능하게 한다.
  - base-name 매칭: /ns/cmd_vel 와 cmd_vel 를 동일 취급(네임스페이스/remap 흡수).

사용:
    # (실행 중 Nav2 에서 캡처한 목록으로)
    python experiments/stage5/compare_cpp_vs_runtime.py \
        --stage2 output/stage2_metadata.json --src-root ~/ros2_ws/src/navigation2 \
        --runtime-topics rt_topics.txt --runtime-services rt_services.txt \
        --runtime-actions rt_actions.txt
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from ros2_sbom.collectors.cpp_ros_interface_extractor import (
    extract_static_graph_cpp, is_valid_topic,
)

# ros2 topic list -t 는 "/name [type]" 형태 → 이름만
_LINE_RE = re.compile(r"^\s*(\S+)")
# 인프라/시뮬 인터페이스 (소스 추출 대상 아님 → 대조에서 제외)
_INFRA = {
    "parameter_events", "rosout", "tf", "tf_static", "clock", "robot_description",
    "diagnostics", "joint_states",
}
_INFRA_SUFFIX = ("_state", "transition_event", "describe_parameters", "get_parameters",
                 "set_parameters", "list_parameters", "get_parameter_types",
                 "set_parameters_atomically", "get_type_description")


def base_name(name: str) -> str:
    return str(name).rstrip("/").rsplit("/", 1)[-1]


def _load_names(path: Path | None) -> set[str]:
    if path is None or not path.exists():
        return set()
    names = set()
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = _LINE_RE.match(line)
        if m:
            names.add(m.group(1))
    return names


def _is_infra(bn: str) -> bool:
    return bn in _INFRA or any(bn.endswith(s) for s in _INFRA_SUFFIX)


def _runtime_basenames(*paths: Path | None) -> set[str]:
    out: set[str] = set()
    for p in paths:
        for full in _load_names(p):
            bn = base_name(full)
            if bn and not _is_infra(bn):
                out.add(bn)
    return out


def _extracted_basenames(stage2: dict, src_root: Path) -> set[str]:
    graph = extract_static_graph_cpp(stage2, src_root)
    out: set[str] = set()
    for node in graph["nodes"]:
        for k in ("publishers", "subscribers", "services", "service_clients",
                  "action_servers", "action_clients"):
            for name in node.get(k, []):
                if is_valid_topic(name):
                    out.add(base_name(name))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage2", type=Path, default=Path("output/stage2_metadata.json"))
    ap.add_argument("--src-root", type=Path,
                    default=Path.home() / "ros2_ws" / "src" / "navigation2")
    ap.add_argument("--runtime-topics", type=Path, default=None)
    ap.add_argument("--runtime-services", type=Path, default=None)
    ap.add_argument("--runtime-actions", type=Path, default=None)
    ap.add_argument("--out", type=Path,
                    default=Path("output/_audit/cpp_vs_runtime.json"))
    args = ap.parse_args()

    stage2 = json.loads(args.stage2.read_text(encoding="utf-8"))
    E = _extracted_basenames(stage2, args.src_root)
    R = _runtime_basenames(args.runtime_topics, args.runtime_services, args.runtime_actions)

    have_runtime = bool(R)
    inter = E & R
    precision = (len(inter) / len(E)) if E else 0.0
    recall = (len(inter) / len(R)) if R else 0.0

    report = {
        "extracted_count": len(E),
        "runtime_count": len(R),
        "matched": sorted(inter),
        "extracted_not_in_runtime": sorted(E - R),   # 오탐 후보 or 미activate 노드
        "runtime_not_extracted": sorted(R - E),        # 놓친 것 or 소스밖(시뮬 등)
        "precision": round(precision, 4),
        "recall_vs_all_runtime": round(recall, 4),
        "caveats": [
            "runtime_not_extracted 에는 /tf·시뮬 등 소스 밖 인터페이스 포함 → recall 은 하한.",
            "extracted_not_in_runtime 는 오탐 or 해당 노드 미activate 둘 다 가능(수동 확인).",
            "base-name 매칭이라 네임스페이스/remap 흡수.",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False))

    print("=" * 66)
    print("C++ 정적 추출 vs runtime 관측 (자동 대조)")
    print("=" * 66)
    print(f"  추출(E)   : {len(E)} 개")
    if not have_runtime:
        print("  runtime(R): 0 — runtime 목록 미제공(빌드/실행 전). E 만 표시.")
        print(f"  추출 인터페이스: {sorted(E)[:20]} ...")
        print("=" * 66)
        return 0
    print(f"  runtime(R): {len(R)} 개 (인프라 제외)")
    print(f"  교집합    : {len(inter)}")
    print("-" * 66)
    print(f"  precision = |E∩R|/|E| : {len(inter)}/{len(E)} = {precision:.3f}  (우리 추출 중 진짜)")
    print(f"  recall*   = |E∩R|/|R| : {len(inter)}/{len(R)} = {recall:.3f}  (*하한, 소스밖 포함)")
    print("-" * 66)
    print(f"  추출했는데 runtime 없음(오탐후보/미activate): {sorted(E - R)[:12]}")
    print(f"  runtime 있는데 못잡음(누락/소스밖)          : {sorted(R - E)[:12]}")
    print(f"\n  리포트: {args.out}")
    print("=" * 66)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
