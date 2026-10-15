"""
ros2_sbom/collectors/runtime_graph_collector.py

Runtime ROS graph 수집기 — 문서 #12 공백(RuntimeSurface 에 publisher/subscriber
정보 없음)을 채우기 위한 최소 collector.

실행 중인 ROS 2 그래프에서 `ros2 node info` 를 읽어 각 노드의
publisher/subscriber/service/action 을 추출하고, Stage 5 의
VDGraph.add_runtime_graph 가 그대로 먹는 runtime_graph.json 포맷으로 변환한다:

    {
      "nodes": [
        {"package": ..., "node": "/x",
         "publishers": [...], "subscribers": [...],
         "services": [...], "service_clients": [...],
         "action_servers": [...], "action_clients": [...]}
      ],
      "remappings": [],          # runtime 는 이미 해석된 이름 → match_base_name 로 처리
      "source": "runtime_ros_graph"
    }

설계:
    * 파싱(parse_node_info)은 순수 함수 → 실행 중 ROS 없이 저장된 덤프로 단위 테스트 가능.
    * package 귀속은 `ros2 node info` 만으로는 알 수 없음 → best-effort(노드명 기반) +
      선택적 node->package 매핑으로 보정(stage2 패키지명과 상관). 이 한계는 명시한다.
    * /parameter_events, /rosout, /<node>/*parameter* 등 인프라 인터페이스는 기본 필터.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

# `ros2 node info` 섹션 헤더 -> runtime_graph 필드
_SECTION_MAP = {
    "Subscribers": "subscribers",
    "Publishers": "publishers",
    "Service Servers": "services",
    "Service Clients": "service_clients",
    "Action Servers": "action_servers",
    "Action Clients": "action_clients",
}

# critical interface 분석에 무의미한 인프라 인터페이스
_INFRA_TOPICS = {"/parameter_events", "/rosout"}
_INFRA_SERVICE_SUFFIXES = (
    "/describe_parameters", "/get_parameter_types", "/get_parameters",
    "/list_parameters", "/set_parameters", "/set_parameters_atomically",
)


def parse_node_info(text: str, node_name: str, filter_infra: bool = True) -> dict[str, Any]:
    """
    `ros2 node info <node>` 한 노드의 출력 텍스트를 파싱한다.
    반환: {"node": node_name, "publishers": [...], ...}
    """
    result: dict[str, Any] = {"node": node_name}
    for field in _SECTION_MAP.values():
        result[field] = []

    current: str | None = None
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line:
            continue
        stripped = line.strip()

        # 섹션 헤더: 들여쓰기 2칸 + "Header:" (뒤에 값 없음)
        header = stripped[:-1] if stripped.endswith(":") else None
        indent = len(line) - len(line.lstrip())
        if header in _SECTION_MAP and indent <= 2:
            current = _SECTION_MAP[header]
            continue

        # 항목 라인: "    /name: type"  (더 깊은 들여쓰기)
        if current and indent >= 4:
            name = stripped.split(":", 1)[0].strip()
            if not name:
                continue
            if filter_infra and _is_infra(current, name):
                continue
            if name not in result[current]:
                result[current].append(name)

    return result


def _is_infra(field: str, name: str) -> bool:
    if name in _INFRA_TOPICS:
        return True
    if field in ("services", "service_clients") and name.endswith(_INFRA_SERVICE_SUFFIXES):
        return True
    return False


def build_runtime_graph(
    node_infos: list[dict[str, Any]],
    package_map: dict[str, str] | None = None,
    source: str = "runtime_ros_graph",
) -> dict[str, Any]:
    """파싱된 노드 목록 -> runtime_graph.json 구조. package 는 best-effort/매핑."""
    package_map = package_map or {}
    nodes = []
    for info in node_infos:
        node_name = info["node"]
        package = package_map.get(node_name) or _guess_package(node_name)
        entry = {"package": package, "node": node_name}
        for field in _SECTION_MAP.values():
            entry[field] = list(info.get(field, []))
        nodes.append(entry)
    return {"nodes": nodes, "remappings": [], "source": source}


def _guess_package(node_name: str) -> str:
    """`ros2 node info` 는 package 를 주지 않음 → 노드명 base 로 best-effort."""
    return node_name.strip("/").split("/")[-1]


# ---------------------------------------------------------------------------
# 실행 중 ROS 2 그래프에서 실측 수집 (subprocess)
# ---------------------------------------------------------------------------

def _run(cmd: list[str], timeout: float) -> str:
    completed = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if completed.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} 실패: {completed.stderr.strip()}")
    return completed.stdout


def list_nodes(timeout: float = 10.0) -> list[str]:
    out = _run(["ros2", "node", "list"], timeout)
    return [line.strip() for line in out.splitlines() if line.strip()]


def collect_live(
    package_map: dict[str, str] | None = None,
    filter_infra: bool = True,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """실행 중인 ROS 2 그래프를 스냅샷한다. ros2 CLI 와 활성 노드가 필요."""
    node_infos = []
    for node in list_nodes(timeout=timeout):
        text = _run(["ros2", "node", "info", node], timeout)
        node_infos.append(parse_node_info(text, node, filter_infra=filter_infra))
    return build_runtime_graph(node_infos, package_map=package_map)


def collect_from_dir(
    dump_dir: str | Path,
    package_map: dict[str, str] | None = None,
    filter_infra: bool = True,
) -> dict[str, Any]:
    """
    오프라인 수집: 미리 저장한 `ros2 node info` 덤프 디렉터리에서 읽는다.
    각 파일명은 노드명을 담되 '/'->'__' 로 치환된 형태로 본다
    (예: /controller_server -> controller_server.txt, __ns__node -> /ns/node).
    """
    dump_dir = Path(dump_dir)
    node_infos = []
    for path in sorted(dump_dir.glob("*.txt")):
        text = path.read_text(encoding="utf-8", errors="replace")
        # 파일 첫 줄이 노드명(/...)이면 그걸 신뢰, 아니면 파일명에서 복원
        first = text.splitlines()[0].strip() if text.strip() else ""
        node_name = first if first.startswith("/") else "/" + path.stem.replace("__", "/").strip("/")
        node_infos.append(parse_node_info(text, node_name, filter_infra=filter_infra))
    return build_runtime_graph(node_infos, package_map=package_map)


def save(graph: dict[str, Any], output: str | Path) -> None:
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(graph, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
