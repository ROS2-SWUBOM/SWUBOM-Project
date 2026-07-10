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
# Nav2 액션 서버 base-name. 우리 추출기는 action_client 만 보므로 서버는 recall 분모에서 제외.
_ACTION_SERVER_NAMES = {
    "compute_path_to_pose", "compute_path_through_poses", "follow_path", "smooth_path",
    "navigate_to_pose", "navigate_through_poses", "spin", "backup", "wait",
    "drive_on_heading", "assisted_teleop", "follow_waypoints",
}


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


_IFACE_KEYS = ("publishers", "subscribers", "services", "service_clients",
               "action_servers", "action_clients")


def _extracted_basenames(stage2: dict, src_root: Path) -> tuple[set[str], dict[str, set[str]]]:
    """추출 인터페이스 base-name 집합과 base-name→소유 패키지 매핑을 반환."""
    graph = extract_static_graph_cpp(stage2, src_root)
    out: set[str] = set()
    owner: dict[str, set[str]] = {}
    for node in graph["nodes"]:
        pkg = node.get("package", "")
        names = [n for k in _IFACE_KEYS for n in node.get(k, [])]
        names += node.get("param_default_topics", [])   # Tier3 회수 토픽 포함
        for name in names:
            if is_valid_topic(name):
                bn = base_name(name)
                out.add(bn)
                owner.setdefault(bn, set()).add(pkg)
    return out, owner


# Nav2 노드 실행파일 base-name → 소유 패키지. stage2 의 executables 는 빌드 산출물
# 이름과 노드명이 어긋나는 경우가 많아(behavior_server 등 누락) 관례 매핑으로 보강한다.
_NODE_TO_PKG = {
    "amcl": "nav2_amcl",
    "controller_server": "nav2_controller",
    "planner_server": "nav2_planner",
    "smoother_server": "nav2_smoother",
    "behavior_server": "nav2_behaviors",
    "bt_navigator": "nav2_bt_navigator",
    "waypoint_follower": "nav2_waypoint_follower",
    "velocity_smoother": "nav2_velocity_smoother",
    "map_server": "nav2_map_server",
    "lifecycle_manager": "nav2_lifecycle_manager",
}


def _launched_packages(nodes_path: Path | None, stage2: dict) -> set[str]:
    """runtime 노드 목록 → 기동된 패키지 집합.

    노드 base-name 을 (1) 관례 매핑, (2) stage2 executables, (3) costmap 특수처리
    로 패키지에 역매핑한다. stage2 executables 만으로는 노드명 불일치로 누락이
    많으므로 관례 매핑을 우선한다.
    """
    node_names = {base_name(n) for n in _load_names(nodes_path)}
    if not node_names:
        return set()
    exe_to_pkg: dict[str, str] = {}
    for pkg in stage2.get("packages", []):
        name = pkg.get("name", "")
        rs = pkg.get("runtime_surface", {}) or {}
        for exe in rs.get("executables", []) or []:
            exe_to_pkg[base_name(str(exe))] = name
    launched: set[str] = set()
    for n in node_names:
        if n in _NODE_TO_PKG:
            launched.add(_NODE_TO_PKG[n])
        elif n in exe_to_pkg:
            launched.add(exe_to_pkg[n])
        if "costmap" in n:            # /local_costmap/local_costmap 등
            launched.add("nav2_costmap_2d")
    return launched


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage2", type=Path, default=Path("output/stage2_metadata.json"))
    ap.add_argument("--src-root", type=Path,
                    default=Path.home() / "ros2_ws" / "src" / "navigation2")
    ap.add_argument("--runtime-topics", type=Path, default=None)
    ap.add_argument("--runtime-services", type=Path, default=None)
    ap.add_argument("--runtime-actions", type=Path, default=None)
    ap.add_argument("--runtime-nodes", type=Path, default=None,
                    help="ros2 node list 덤프 — 어떤 패키지가 기동됐는지 판정(교란 분해용)")
    ap.add_argument("--out", type=Path,
                    default=Path("output/_audit/cpp_vs_runtime.json"))
    args = ap.parse_args()

    stage2 = json.loads(args.stage2.read_text(encoding="utf-8"))
    E, owner = _extracted_basenames(stage2, args.src_root)
    R = _runtime_basenames(args.runtime_topics, args.runtime_services, args.runtime_actions)
    launched = _launched_packages(args.runtime_nodes, stage2)

    have_runtime = bool(R)
    inter = E & R
    precision = (len(inter) / len(E)) if E else 0.0
    recall = (len(inter) / len(R)) if R else 0.0

    # ── 교란 분해: 단일 launch 관측의 구조적 불일치를 자동 분류 ──
    e_not_r = sorted(E - R)
    r_not_e = sorted(R - E)
    conditional = None
    if launched:
        # E\R 을 '해당 패키지 미기동' vs '기동됐는데 부재'로 가른다.
        pkg_not_launched, launched_but_absent = [], []
        for n in e_not_r:
            pkgs = owner.get(n, set())
            if pkgs and not (pkgs & launched):
                pkg_not_launched.append(n)     # 소유 패키지가 안 떴음 → 오탐 아님
            else:
                launched_but_absent.append(n)  # 기동됐는데 없음 → 오탐 or 미activate/플러그인
        e_cond = len(E) - len(pkg_not_launched)
        # R\E 에서 액션서버(우리는 client 만 추출)를 recall 분모에서 제외
        r_action_server = [n for n in r_not_e if n in _ACTION_SERVER_NAMES]
        r_fair = len(R) - len(r_action_server)
        conditional = {
            "launched_packages": sorted(launched),
            "E_not_R_package_not_launched": pkg_not_launched,
            "E_not_R_launched_but_absent": launched_but_absent,
            "precision_launched_only": round(len(inter) / e_cond, 4) if e_cond else 0.0,
            "R_not_E_action_servers_excluded": r_action_server,
            "recall_excl_action_servers": round(len(inter) / r_fair, 4) if r_fair else 0.0,
        }

    report = {
        "runtime_environment": {
            "nodes": len(_load_names(args.runtime_nodes)),
            "launched_packages": sorted(launched),
        },
        "extracted_count": len(E),
        "runtime_count": len(R),
        "matched": sorted(inter),
        "extracted_not_in_runtime": e_not_r,   # 오탐 후보 or 미activate 노드
        "runtime_not_extracted": r_not_e,        # 놓친 것 or 소스밖(시뮬 등)
        "precision": round(precision, 4),
        "recall_vs_all_runtime": round(recall, 4),
        "conditional_decomposition": conditional,
        "caveats": [
            "precision/recall 은 하한. 단일 launch 관측이라 미기동 노드·플러그인 미로드로 인한 "
            "구조적 불일치가 포함된다.",
            "conditional_decomposition: E\\R 중 '소유 패키지 미기동'은 오탐이 아니다 → 기동 "
            "서브시스템만 본 precision_launched_only 가 공정한 상한 근사.",
            "R\\E 의 액션 서버는 우리 추출이 client 만 보므로 recall 분모에서 제외.",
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
    print(f"  precision = |E∩R|/|E| : {len(inter)}/{len(E)} = {precision:.3f}  (하한)")
    print(f"  recall*   = |E∩R|/|R| : {len(inter)}/{len(R)} = {recall:.3f}  (*하한, 소스밖 포함)")
    if conditional:
        print("-" * 66)
        print("  [교란 분해] 단일 launch 관측의 구조적 불일치 제거:")
        print(f"    기동 패키지: {len(launched)}개 → E\\R 중 미기동 소유 "
              f"{len(conditional['E_not_R_package_not_launched'])}건은 오탐 아님")
        print(f"    precision (기동 서브시스템만) : {conditional['precision_launched_only']:.3f}")
        print(f"    recall (액션서버 제외)        : {conditional['recall_excl_action_servers']:.3f}")
    print("-" * 66)
    print(f"  추출했는데 runtime 없음: {e_not_r[:10]}")
    print(f"  runtime 있는데 못잡음  : {r_not_e[:10]}")
    print(f"\n  리포트: {args.out}")
    print("=" * 66)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
