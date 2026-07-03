"""
ros2_sbom/collectors/static_ros_interface_extractor.py

정적 ROS interface 추출기 — 문서 #12 공백 보완(세연).

runtime_graph_collector 가 '실행 중' 노드를 스냅샷한다면, 이 모듈은 '소스에서'
publisher/subscriber/service/action 을 정적으로 추출한다(노드 실행 불필요). Python
소스의 create_publisher / create_subscription / create_service / create_client /
ActionServer / ActionClient 호출에서 인터페이스 이름을 뽑는다.

효과:
    현재 Stage 5 는 published_topics 가 없으면 도달성이 전부 '이름 keyword 추론'이 되어
    오탐이 폭증한다(실측: 실제 Nav2 /cmd_vel ← 27/40 패키지). 이 추출기로 실제
    create_publisher('/cmd_vel') 호출을 찾아내면, keyword 추측이 아니라 **소스 근거**로
    도달성을 세울 수 있다.

한계:
    - Python AST 만. C++ 노드는 소스가 stage2 에 없어(install 스캔) 정적 추출 불가 →
      별도 C++ 소스 스캐너 필요(후속). 그래서 실제 Nav2(C++ 중심)엔 제한적, D2 fixture
      (Python 노드)엔 완전 적용.
    - 인터페이스 이름이 문자열 리터럴이 아니면(변수/f-string) 정적으로 못 딴다.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

# 호출 이름 -> runtime_graph 필드
_PUBSUB_METHODS = {
    "create_publisher": "publishers",
    "create_subscription": "subscribers",
    "create_service": "services",
    "create_client": "service_clients",
    "create_action_server": "action_servers",
    "create_action_client": "action_clients",
}
# 생성자 형태(ActionServer(self, Type, 'name', cb) 등)
_CTOR_METHODS = {
    "ActionServer": "action_servers",
    "ActionClient": "action_clients",
}
_FIELDS = ("publishers", "subscribers", "services", "service_clients",
           "action_servers", "action_clients")


def extract_from_source(text: str) -> dict[str, Any]:
    """Python 소스 문자열에서 인터페이스와 노드명을 추출."""
    result: dict[str, Any] = {f: [] for f in _FIELDS}
    result["node_name"] = None
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return result

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fname = _call_name(node.func)
        if fname is None:
            continue

        # 노드명: super().__init__("node_name") / create_node("node_name")
        if fname in ("__init__", "create_node"):
            name = _first_str_arg(node)
            if name and result["node_name"] is None:
                result["node_name"] = name
            continue

        field = _PUBSUB_METHODS.get(fname) or _CTOR_METHODS.get(fname)
        if not field:
            continue
        iface = _first_str_arg(node)
        if iface and iface not in result[field]:
            result[field].append(iface)

    return result


def _call_name(func: ast.AST) -> str | None:
    if isinstance(func, ast.Attribute):
        return func.attr
    if isinstance(func, ast.Name):
        return func.id
    return None


def _first_str_arg(call: ast.Call) -> str | None:
    for arg in call.args:
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            return arg.value
    return None


# ---------------------------------------------------------------------------
# 패키지 / stage2 단위
# ---------------------------------------------------------------------------

def _resolve_path(pkg: dict[str, Any], filepath: str) -> Path:
    path = Path(str(filepath)).expanduser()
    if path.is_absolute():
        return path
    install_metadata = pkg.get("install_metadata", {}) or {}
    for root in (install_metadata.get("install_path"), pkg.get("install_path"), pkg.get("path")):
        if not root:
            continue
        candidate = Path(str(root)).expanduser() / path
        if candidate.exists():
            return candidate
    return path


def extract_package(pkg: dict[str, Any]) -> dict[str, Any] | None:
    """한 stage2 패키지의 python_files 를 스캔해 runtime_graph 노드 1개를 만든다."""
    surface = pkg.get("runtime_surface", {}) or {}
    agg: dict[str, list[str]] = {f: [] for f in _FIELDS}
    node_name: str | None = None

    for filepath in surface.get("python_files", []) or []:
        if str(filepath).endswith(".so"):
            continue
        path = _resolve_path(pkg, filepath)
        if not path.exists():
            continue
        info = extract_from_source(path.read_text(encoding="utf-8", errors="replace"))
        node_name = node_name or info["node_name"]
        for f in _FIELDS:
            for name in info[f]:
                if name not in agg[f]:
                    agg[f].append(name)

    if not any(agg[f] for f in _FIELDS):
        return None

    pkg_name = pkg.get("name", "")
    node = {"package": pkg_name, "node": node_name or f"/{pkg_name}"}
    node.update(agg)
    return node


def extract_static_graph(stage2: dict[str, Any]) -> dict[str, Any]:
    """stage2 전체 → runtime_graph.json 포맷(정적 추출)."""
    nodes = []
    for pkg in stage2.get("packages", []):
        if isinstance(pkg, dict):
            node = extract_package(pkg)
            if node:
                nodes.append(node)
    return {"nodes": nodes, "remappings": [], "source": "static_source_call"}


def merge_into_stage2(stage2: dict[str, Any]) -> dict[str, Any]:
    """정적 추출 결과를 각 패키지 runtime_surface 의 interface 필드로 병합(실측 interface).
    vd_graph 가 읽는 키로 매핑: publishers→published_topics, subscribers→subscriptions 등.
    반환: 병합된 stage2(사본)."""
    key_map = {
        "publishers": "published_topics",
        "subscribers": "subscriptions",
        "services": "services",
        "service_clients": "service_clients",
        "action_servers": "action_servers",
        "action_clients": "action_clients",
    }
    import copy
    merged = copy.deepcopy(stage2)
    for pkg in merged.get("packages", []):
        if not isinstance(pkg, dict):
            continue
        node = extract_package(pkg)
        if not node:
            continue
        surface = pkg.setdefault("runtime_surface", {})
        for src_field, dst_key in key_map.items():
            values = node.get(src_field, [])
            if values:
                existing = surface.get(dst_key, []) or []
                surface[dst_key] = list(dict.fromkeys(list(existing) + list(values)))
    return merged
