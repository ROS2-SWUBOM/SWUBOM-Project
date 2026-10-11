#!/usr/bin/env python3
"""정적 인터페이스 엣지 ↔ 런타임 endpoint 대조 (scenario-bounded reconciliation)

기준 문서: 「PBL 은아 - 대조 판정 정의서」(2026-09-29, 결정본)
  - 라벨: CONFIRMED_ENDPOINT / UNKNOWN(4 하위 사유) / RUNTIME_ONLY
  - REFUTED, NOT_OBSERVED_IN_COMPLETE_CAPTURE 는 쓰지 않는다.
  - 판정 순서: ① mapping → ② 시나리오 범위 → ③ 기동 여부 → ④ endpoint 대조
  - 인터페이스 매칭 우선순위: exact > remapping > namespace_allowed > basename_fallback
  - 일치율 두 벌: strict(basename_fallback 제외) / lenient(포함)
  - 일치율 분모 = 판정 가능 = 범위 내 − node_not_started − mapping_unresolved

사용 예 (PiCar 시나리오 B):

    python3 scripts/reconcile_runtime.py \
      --static  output/picar-b/stage5_graph_static.json \
      --runtime output/picar_runtime_graph_cmd_vel_estop.json \
      --mapping config/picar_node_package_map.json \
      --scenario evidence/picar_bridge_cmd_vel_estop/scenario_b_cmd_vel_estop_metadata.yaml \
      --output  output/reconcile/picar_cmd_vel_estop.json \
      --markdown output/reconcile/picar_cmd_vel_estop.md

--static 에는 두 형식 모두 넣을 수 있다.
  (a) run_stage5.py --graph-output 으로 만든 그래프 (edges[] 에 inference_method 가 있음) ← 권장
  (b) static_interface_graph.json 같은 nodes[] 형식 (근거 등급은 파일의 source 값으로 통일)
(a)에서는 evidence_source 가 runtime_ros_graph 인 엣지를 정적 엣지에서 자동 제외한다.

외부 패키지 없이 표준 라이브러리만 쓴다. YAML 시나리오는 PyYAML이 있으면 그걸 쓰고,
없으면 이 파일의 간이 파서(평평한 key: value / [a, b] / - item 목록)로 읽는다.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Iterable

# ---------------------------------------------------------------------------
# 상수
# ---------------------------------------------------------------------------
CONFIRMED = "CONFIRMED_ENDPOINT"
UNKNOWN = "UNKNOWN"
RUNTIME_ONLY = "RUNTIME_ONLY"

R_MAPPING = "mapping_unresolved"
R_SCOPE = "out_of_scenario_scope"
R_NOT_STARTED = "node_not_started"
R_NOT_OBSERVED = "not_observed_in_partial_capture"
EXCLUDED_FROM_DENOMINATOR = {R_MAPPING, R_SCOPE, R_NOT_STARTED}

M_EXACT = "exact"
M_REMAP = "remapping"
M_NS = "namespace_allowed"
M_BASENAME = "basename_fallback"
STRICT_METHODS = {M_EXACT, M_REMAP, M_NS}

# 엣지 kind → (인터페이스 종류, 런타임 노드 dict 의 키)
EDGE_KIND_TO_RUNTIME = {
    "node_publishes_topic": ("topic", "publishers"),
    "node_subscribes_topic": ("topic", "subscribers"),
    "node_provides_service": ("service", "services"),
    "node_calls_service": ("service", "service_clients"),
    "node_provides_action": ("action", "action_servers"),
    "node_calls_action": ("action", "action_clients"),
}
RUNTIME_KEY_TO_KIND = {v[1]: k for k, v in EDGE_KIND_TO_RUNTIME.items()}

# ROS 2 가 모든 노드에 자동으로 붙이는 인프라 endpoint. RUNTIME_ONLY 로 세면 숫자만 부풀린다.
INFRA_TOPICS = {"/rosout", "/parameter_events", "/bond", "/clock"}
INFRA_TOPIC_SUFFIXES = ("/transition_event",)   # lifecycle 노드가 자동으로 발행
INFRA_SERVICE_SUFFIXES = (
    "/describe_parameters", "/get_parameter_types", "/get_parameters",
    "/list_parameters", "/set_parameters", "/set_parameters_atomically",
    "/get_type_description",
    # lifecycle 노드 공통 서비스
    "/change_state", "/get_state", "/get_available_states",
    "/get_available_transitions", "/get_transition_graph",
)

RUNTIME_EVIDENCE_SOURCES = {"runtime_ros_graph", "runtime"}


# ---------------------------------------------------------------------------
# 자료 구조
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class StaticEdge:
    edge_id: str
    package: str | None
    node_name: str            # '/controller_server' 처럼 '/' 로 시작하도록 정규화
    kind: str                 # node_publishes_topic …
    interface: str            # '/cmd_vel'
    grade: str                # source_call / keyword / …
    evidence_source: str | None = None
    level: str = "node"       # "node" | "package" (src 가 pkg:<이름> 인 패키지 단위 엣지)


@dataclass
class EdgeResult:
    static_edge: str
    package: str | None
    static_node: str
    kind: str
    interface: str
    grade: str
    label: str
    reason: str | None = None
    canonical_node: str | None = None
    match_method: str | None = None
    runtime_interface: str | None = None
    note: str | None = None


@dataclass
class Scenario:
    name: str = "unnamed"
    expected_nodes: list[str] = field(default_factory=list)
    expected_interfaces: list[str] = field(default_factory=list)
    namespace_map: dict[str, str] = field(default_factory=dict)
    observation_window_seconds: float | None = None
    scenario_type: str | None = None
    planned_scenarios: int | None = None
    executed_scenarios: int | None = None
    raw: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# 이름 정규화 / canonical node matching
# ---------------------------------------------------------------------------
def norm_name(name: str) -> str:
    """ROS 이름을 '/a/b' 형태로 정규화 (앞 '/' 보장, 끝 '/' 제거, '//' 제거)."""
    name = (name or "").strip()
    while "//" in name:
        name = name.replace("//", "/")
    if not name.startswith("/"):
        name = "/" + name
    if len(name) > 1 and name.endswith("/"):
        name = name[:-1]
    return name


def basename(name: str) -> str:
    return norm_name(name).rsplit("/", 1)[-1]


def parse_static_node_id(node_id: str) -> tuple[str | None, str] | None:
    """'node:nav2_controller:controller_server' → ('nav2_controller', '/controller_server')
    'node:/picar_b_bridge' (런타임식, 패키지 없음) → (None, '/picar_b_bridge')
    node 가 아니면 None."""
    if not node_id.startswith("node:"):
        return None
    rest = node_id[len("node:"):]
    if rest.startswith("/"):
        return None, norm_name(rest)
    if ":" in rest:
        pkg, name = rest.split(":", 1)
        return pkg, norm_name(name)
    return None, norm_name(rest)


def parse_interface_id(iface_id: str) -> tuple[str, str]:
    """'topic:/cmd_vel' → ('topic', '/cmd_vel'). 접두어가 없으면 ('', 이름)."""
    for prefix in ("topic:", "service:", "action:", "iface:", "interface:"):
        if iface_id.startswith(prefix):
            return prefix[:-1], norm_name(iface_id[len(prefix):])
    return "", norm_name(iface_id)


def resolve_node(package: str | None, static_name: str,
                 mapping: dict[str, str]) -> tuple[str | None, str | None]:
    """정적 노드 → 런타임 canonical 노드 이름.

    규칙 (docs/canonical_matching.md 와 동일):
      1. mapping(런타임 노드 → 패키지)에서 패키지가 같은 런타임 노드만 후보로 둔다.
      2. 정적 이름에 namespace 가 있으면 전체 이름이 같아야 하고,
         없으면 basename 이 같으면 된다.
      3. 후보가 정확히 1개일 때만 확정. 0개 → mapping_unresolved,
         2개 이상 → mapping_unresolved(ambiguous) — 사람이 mapping 을 고쳐야 한다.
      4. 정적 엣지에 패키지가 없으면 매핑 검증이 불가능하므로 mapping_unresolved.
    반환: (canonical, note)
    """
    if not package:
        return None, "static node has no package"
    has_ns = static_name.count("/") > 1
    cands = []
    for rnode, rpkg in mapping.items():
        if rpkg != package:
            continue
        r = norm_name(rnode)
        if (has_ns and r == static_name) or (not has_ns and basename(r) == basename(static_name)):
            cands.append(r)
    if len(cands) == 1:
        return cands[0], None
    if len(cands) > 1:
        return None, f"ambiguous: {sorted(cands)}"
    return None, None


def resolve_candidates(edge: "StaticEdge", mapping: dict[str, str]) -> tuple[list[str], str | None]:
    """정적 엣지 → 런타임 후보 노드 목록.

    - 노드 단위 + 패키지 있음 : resolve_node 규칙 그대로 (0 또는 1개)
    - 노드 단위 + 패키지 없음 : mapping 키에서 전체 이름 일치, 없으면 basename 이 유일할 때만
    - 패키지 단위(pkg:...)    : 그 패키지로 매핑된 런타임 노드 전부 (하나라도 endpoint 가 있으면 확인)
    """
    if edge.level == "package":
        cands = sorted(norm_name(r) for r, p in mapping.items() if p == edge.package)
        if not cands:
            return [], "package not in mapping"
        return cands, f"package-level edge ({len(cands)} runtime nodes)" if len(cands) > 1 else "package-level edge"
    if edge.package:
        canon, note = resolve_node(edge.package, edge.node_name, mapping)
        return ([canon] if canon else []), note
    keys = [norm_name(r) for r in mapping]
    if edge.node_name in keys:
        return [edge.node_name], "name-only (static edge has no package)"
    hits = [k for k in keys if basename(k) == basename(edge.node_name)]
    if len(hits) == 1:
        return hits, "name-only basename (static edge has no package)"
    return [], ("ambiguous name-only: " + str(hits)) if hits else "static node has no package"


# ---------------------------------------------------------------------------
# 인터페이스 매칭
# ---------------------------------------------------------------------------
DIRECTION_TO_RKEY = {
    "publish": "publishers", "publisher": "publishers", "publishers": "publishers", "pub": "publishers",
    "subscribe": "subscribers", "subscriber": "subscribers", "subscribers": "subscribers", "sub": "subscribers",
    "service": "services", "service_server": "services", "services": "services",
    "client": "service_clients", "service_client": "service_clients", "service_clients": "service_clients",
    "action_server": "action_servers", "action_servers": "action_servers",
    "action_client": "action_clients", "action_clients": "action_clients",
}

RemapKey = tuple  # (node | None, runtime_key | None, declared_name)


def build_remap(remappings: Iterable) -> dict[RemapKey, str]:
    """remapping 목록 → {(node, 방향, 선언 이름): 실제 이름}.

    지원 형식
      - 노드·방향 한정: {"node": "/controller_server", "direction": "publish",
                         "declared": "/cmd_vel", "effective": "/cmd_vel_nav"}   ← 세연 effective_remappings.json
      - 전역: {"from","to"} / [from, to] / "from:=to"   (node·방향 None)
    Nav2 처럼 같은 /cmd_vel 이 노드마다 다르게 바뀌면 전역 매핑은 틀린다. 노드·방향 한정 항목이 우선한다.
    """
    out: dict[RemapKey, str] = {}
    if isinstance(remappings, dict):
        remappings = remappings.get("entries") or remappings.get("remappings") or []
    for r in remappings or []:
        node = rkey = src = dst = None
        if isinstance(r, dict):
            src = r.get("declared") or r.get("from") or r.get("src") or r.get("source")
            dst = r.get("effective") or r.get("to") or r.get("dst") or r.get("target")
            node = norm_name(r["node"]) if r.get("node") else None
            d = r.get("direction")
            rkey = DIRECTION_TO_RKEY.get(str(d).lower()) if d else None
        elif isinstance(r, (list, tuple)) and len(r) == 2:
            src, dst = r
        elif isinstance(r, str) and ":=" in r:
            src, dst = r.split(":=", 1)
        if src and dst:
            out[(node, rkey, norm_name(src))] = norm_name(dst)
    return out


def remap_lookup(remap: dict, name: str, node: str | None = None, rkey: str | None = None) -> str | None:
    for key in ((node, rkey, name), (node, None, name), (None, rkey, name), (None, None, name)):
        if key in remap:
            return remap[key]
    return None


def apply_namespace_map(name: str, ns_map: dict[str, str]) -> list[str]:
    """시나리오가 허용한 namespace 치환 결과들. ns_map 예: {'/': '/robot1'} 또는 {'/a': '/b'}."""
    out = []
    n = norm_name(name)
    for src, dst in ns_map.items():
        s, d = norm_name(src), norm_name(dst)
        if s == "/":
            out.append(norm_name(d + n))
        elif n == s or n.startswith(s + "/"):
            out.append(norm_name(d + n[len(s):]))
    return out


def match_interface(static_iface: str, runtime_ifaces: Iterable[str],
                    remap: dict, ns_map: dict[str, str],
                    node: str | None = None, rkey: str | None = None) -> tuple[str, str] | None:
    """우선순위대로 매칭. 반환 (method, runtime_interface) 또는 None.
    node·rkey 를 주면 그 노드·방향에 한정된 remapping 을 먼저 찾는다."""
    rset = [norm_name(x) for x in runtime_ifaces]
    s = norm_name(static_iface)
    if s in rset:
        return M_EXACT, s
    target = remap_lookup(remap, s, node, rkey)
    if target and target in rset:
        return M_REMAP, target
    for cand in apply_namespace_map(s, ns_map):
        if cand in rset:
            return M_NS, cand
    b = basename(s)
    hits = [r for r in rset if basename(r) == b]
    if len(hits) == 1:
        return M_BASENAME, hits[0]
    # basename 후보가 여럿이면 어느 것인지 귀속할 수 없으므로 매칭하지 않는다.
    return None


# ---------------------------------------------------------------------------
# 입력 읽기
# ---------------------------------------------------------------------------
def sha256_of(path: Path | None) -> str | None:
    if not path or not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _mini_yaml(text: str) -> dict:
    """평평한 YAML 간이 파서. key: value, key: [a, b], key:\\n  - a 형식만 지원."""
    out: dict = {}
    cur_key = None
    for raw in text.splitlines():
        line = raw.split(" #", 1)[0].rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.lstrip().startswith("- ") and cur_key is not None:
            if not isinstance(out.get(cur_key), list):
                out[cur_key] = []
            out[cur_key].append(_scalar(line.lstrip()[2:]))
            continue
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            k, v = k.strip(), v.strip()
            cur_key = k
            if v == "":
                out[k] = None
            elif v.startswith("[") and v.endswith("]"):
                inner = v[1:-1].strip()
                out[k] = [_scalar(x) for x in inner.split(",")] if inner else []
            else:
                out[k] = _scalar(v)
    return out


def _scalar(v: str):
    v = v.strip().strip('"').strip("'")
    for cast in (int, float):
        try:
            return cast(v)
        except ValueError:
            pass
    if v.lower() in ("true", "false"):
        return v.lower() == "true"
    return v


def load_scenario(path: Path | None) -> Scenario:
    if path is None:
        return Scenario()
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        d = json.loads(text)
    else:
        try:
            import yaml  # type: ignore
            d = yaml.safe_load(text) or {}
        except ImportError:
            d = _mini_yaml(text)
    cov = d.get("coverage") if isinstance(d.get("coverage"), dict) else {}
    ns = d.get("namespace_map") or {}
    return Scenario(
        name=str(d.get("scenario") or path.stem),
        expected_nodes=[norm_name(x) for x in (d.get("expected_nodes") or [])],
        expected_interfaces=[norm_name(x) for x in (d.get("expected_interfaces") or [])],
        namespace_map=ns if isinstance(ns, dict) else {},
        observation_window_seconds=d.get("observation_window_seconds"),
        scenario_type=d.get("scenario_type"),
        planned_scenarios=d.get("planned_scenarios") or cov.get("planned_scenarios"),
        executed_scenarios=d.get("executed_scenarios") or cov.get("executed_scenarios"),
        raw=d,
    )


def load_static_edges(data: dict) -> tuple[list[StaticEdge], dict]:
    """정적 그래프 → 인터페이스 엣지 목록. 두 형식 지원 (모듈 docstring 참고)."""
    info = {"format": None, "excluded_runtime_edges": 0, "non_interface_edges": 0}
    edges: list[StaticEdge] = []
    if isinstance(data.get("edges"), list):
        info["format"] = "stage5_graph"
        for e in data["edges"]:
            kind = e.get("kind")
            if kind not in EDGE_KIND_TO_RUNTIME:
                info["non_interface_edges"] += 1
                continue
            if (e.get("evidence_source") or "") in RUNTIME_EVIDENCE_SOURCES:
                info["excluded_runtime_edges"] += 1
                continue
            src = str(e.get("src", ""))
            level = "node"
            parsed = parse_static_node_id(src)
            if parsed is None and src.startswith("pkg:"):
                # 패키지에서 바로 인터페이스로 가는 엣지 (키워드 추론 등). 노드를 모르므로 패키지 단위로 대조.
                parsed, level = (src[len("pkg:"):], "*"), "package"
                info["package_level_edges"] = info.get("package_level_edges", 0) + 1
            if parsed is None:
                info["unparsed_interface_edges"] = info.get("unparsed_interface_edges", 0) + 1
                info.setdefault("unparsed_src_examples", [])
                if len(info["unparsed_src_examples"]) < 5:
                    info["unparsed_src_examples"].append(src)
                continue
            pkg, name = parsed
            _, iface = parse_interface_id(e.get("dst", ""))
            edges.append(StaticEdge(
                edge_id=f"{src} -[{kind}]-> {e.get('dst')}",
                package=pkg, node_name=name, kind=kind, interface=iface,
                grade=str(e.get("inference_method") or "unknown"),
                evidence_source=e.get("evidence_source"), level=level,
            ))
    elif isinstance(data.get("nodes"), list):
        info["format"] = "interface_graph"
        grade = str(data.get("source") or "unknown")
        for n in data["nodes"]:
            pkg = n.get("package")
            name = norm_name(n.get("node") or n.get("name") or "")
            for rkey, kind in RUNTIME_KEY_TO_KIND.items():
                for iface in n.get(rkey) or []:
                    iface = norm_name(iface)
                    edges.append(StaticEdge(
                        edge_id=f"node:{pkg}:{name.lstrip('/')} -[{kind}]-> {iface}",
                        package=pkg, node_name=name, kind=kind, interface=iface, grade=grade,
                    ))
    else:
        raise ValueError("정적 그래프 형식을 알 수 없음: 'edges' 또는 'nodes' 키가 필요")
    # 중복 제거 (같은 엣지가 여러 근거로 두 번 들어간 경우 첫 번째만)
    seen, uniq = set(), []
    for e in edges:
        key = (e.package, e.node_name, e.kind, e.interface)
        if key in seen:
            continue
        seen.add(key)
        uniq.append(e)
    info["duplicate_edges_dropped"] = len(edges) - len(uniq)
    return uniq, info


def runtime_index(runtime: dict) -> dict[str, dict[str, list[str]]]:
    """{'/node': {'publishers': [...], ...}}"""
    idx: dict[str, dict[str, list[str]]] = {}
    for n in runtime.get("nodes") or []:
        name = norm_name(n.get("node") or n.get("name") or "")
        idx[name] = {k: [norm_name(x) for x in (n.get(k) or [])] for k in RUNTIME_KEY_TO_KIND}
    return idx


def is_infra(rkey: str, iface: str) -> bool:
    iface = norm_name(iface)
    if iface in INFRA_TOPICS:
        return True
    if rkey in ("publishers", "subscribers") and iface.endswith(INFRA_TOPIC_SUFFIXES):
        return True
    if rkey in ("services", "service_clients") and iface.endswith(INFRA_SERVICE_SUFFIXES):
        return True
    return False


# ---------------------------------------------------------------------------
# 판정
# ---------------------------------------------------------------------------
def label_edge(edge: StaticEdge, rt_idx: dict, scenario: Scenario,
               mapping: dict[str, str], remap: dict[str, str]) -> EdgeResult:
    res = EdgeResult(static_edge=edge.edge_id, package=edge.package, static_node=edge.node_name,
                     kind=edge.kind, interface=edge.interface, grade=edge.grade, label=UNKNOWN)
    # ① mapping
    cands, note = resolve_candidates(edge, mapping)
    res.note = note
    if not cands:
        res.reason = R_MAPPING
        return res
    res.canonical_node = cands[0] if len(cands) == 1 else ",".join(cands)
    # ② 시나리오 범위 (③보다 먼저 — 순서를 바꾸면 '범위 밖'과 '안 떴음'이 섞인다)
    in_scope = [c for c in cands if c in scenario.expected_nodes]
    if not in_scope:
        res.reason = R_SCOPE
        return res
    # ③ 기동 여부
    started = [c for c in in_scope if c in rt_idx]
    if not started:
        res.reason = R_NOT_STARTED
        return res
    # ④ endpoint 대조 — 같은 방향만. 노드·방향 한정 remapping 을 먼저 본다.
    _, rkey = EDGE_KIND_TO_RUNTIME[edge.kind]
    for c in started:
        hit = match_interface(edge.interface, rt_idx[c][rkey], remap, scenario.namespace_map, c, rkey)
        if hit:
            res.label, res.match_method, res.runtime_interface = CONFIRMED, hit[0], hit[1]
            res.canonical_node = c
            return res
    res.reason = R_NOT_OBSERVED
    # 방향만 다른 경우는 따로 적어둔다 (정적이 발행/구독을 뒤집어 추출했을 가능성)
    for c in started:
        for other_key, ifaces in rt_idx[c].items():
            if other_key != rkey and match_interface(edge.interface, ifaces, remap,
                                                     scenario.namespace_map, c, other_key):
                res.note = ((note + "; ") if note else "") + f"observed with other direction: {c} {other_key}"
                return res
    return res


def find_runtime_only(rt_idx: dict, static_edges: list[StaticEdge], mapping: dict[str, str],
                      remap: dict[str, str], ns_map: dict[str, str], keep_infra: bool,
                      declared_packages: set[str] | None = None):
    """런타임 endpoint 중 정적 그래프에 대응 엣지가 없는 것.

    반환 (in_scope, outside, infra_skipped)
      in_scope : 정적 그래프가 다룬 패키지의 노드인데 정적이 놓친 endpoint  ← 주 보고 대상
      outside  : 정적 그래프에 아예 없는 패키지(시뮬레이터 등)의 endpoint   ← 별도 집계
    """
    by_canon: dict[str, list[StaticEdge]] = defaultdict(list)
    for e in static_edges:
        cands, _ = resolve_candidates(e, mapping)
        for c in cands:
            by_canon[c].append(e)
    static_pkgs = declared_packages if declared_packages is not None else {e.package for e in static_edges if e.package}
    out, outside, infra_skipped = [], [], 0
    for rnode, ifmap in sorted(rt_idx.items()):
        pkg = mapping.get(rnode)
        for rkey, ifaces in ifmap.items():
            kind = RUNTIME_KEY_TO_KIND[rkey]
            for iface in ifaces:
                if not keep_infra and is_infra(rkey, iface):
                    infra_skipped += 1
                    continue
                covered = any(
                    e.kind == kind and match_interface(e.interface, [iface], remap, ns_map, rnode, rkey)
                    for e in by_canon.get(rnode, [])
                )
                if covered:
                    continue
                item = {
                    "label": RUNTIME_ONLY, "runtime_node": rnode, "kind": kind,
                    "runtime_interface": iface, "mapped_package": pkg,
                    "note": None if rnode in mapping else "runtime node not in mapping",
                }
                (out if pkg in static_pkgs else outside).append(item)
    return out, outside, infra_skipped


def static_package_scope(data: dict, edges: list[StaticEdge]) -> set[str]:
    """Include CRG packages even when no static interface edge was extracted."""
    packages = {edge.package for edge in edges if edge.package}
    nodes = data.get("nodes") or []
    if isinstance(nodes, dict):
        nodes = [{"id": key, **value} for key, value in nodes.items()]
    for node in nodes:
        identifier = str(node.get("id") or "")
        if identifier.startswith("pkg:"):
            packages.add(identifier[4:])
        if node.get("package"):
            packages.add(str(node["package"]))
    return packages


# ---------------------------------------------------------------------------
# 집계
# ---------------------------------------------------------------------------
def rate(num: int, den: int) -> float | None:
    return round(num / den, 4) if den else None


def summarize(results: list[EdgeResult]) -> dict:
    groups: dict[str, list[EdgeResult]] = defaultdict(list)
    for r in results:
        groups[r.grade].append(r)
    rows = {}
    for grade in sorted(groups) + ["__total__"]:
        rs = results if grade == "__total__" else groups[grade]
        reasons = Counter(r.reason for r in rs if r.label == UNKNOWN)
        conf = [r for r in rs if r.label == CONFIRMED]
        strict = sum(1 for r in conf if r.match_method in STRICT_METHODS)
        lenient = len(conf)
        # 정의서 5절 그대로:
        #   범위 내   = 정적 엣지 − out_of_scenario_scope
        #   판정 가능 = 범위 내 − node_not_started − mapping_unresolved
        in_scope = len(rs) - reasons[R_SCOPE]
        decidable = in_scope - reasons[R_NOT_STARTED] - reasons[R_MAPPING]
        not_obs = reasons[R_NOT_OBSERVED]
        # strict 분모: basename_fallback 으로만 확정된 엣지는 strict 에서는 '미관측'으로 본다.
        rows["계" if grade == "__total__" else grade] = {
            "static_edges": len(rs),
            "in_scope": in_scope,
            "decidable": decidable,
            "confirmed_strict": strict,
            "confirmed_lenient": lenient,
            "not_observed": not_obs,
            "confirmation_rate_strict": rate(strict, decidable),
            "confirmation_rate_lenient": rate(lenient, decidable),
            "unknown_reasons": dict(reasons),
            "match_methods": dict(Counter(r.match_method for r in conf)),
        }
    return rows


def compute_coverage(scenario: Scenario, rt_idx: dict) -> dict:
    exp = scenario.expected_nodes
    observed = [n for n in exp if n in rt_idx]
    unstarted = [n for n in exp if n not in rt_idx]
    all_rt_ifaces = {i for m in rt_idx.values() for lst in m.values() for i in lst}
    exp_if = scenario.expected_interfaces
    obs_if = [i for i in exp_if if i in all_rt_ifaces]
    cov = {
        "expected_nodes": len(exp),
        "observed_nodes": len(observed),
        "node_activation_coverage": rate(len(observed), len(exp)),
        "expected_interfaces": len(exp_if),
        "observed_interfaces": len(obs_if),
        "interface_activation_coverage": rate(len(obs_if), len(exp_if)),
        "planned_scenarios": scenario.planned_scenarios,
        "executed_scenarios": scenario.executed_scenarios,
        # planned/executed 가 없으면 metadata 에 적힌 scenario_coverage 값을 그대로 옮긴다(선언값).
        "scenario_coverage": (rate(scenario.executed_scenarios or 0, scenario.planned_scenarios or 0)
                              if scenario.planned_scenarios else scenario.raw.get("scenario_coverage")),
        "observation_window_seconds": scenario.observation_window_seconds,
        # D4: complete 조건(관측 시간 기준 포함)이 아직 정의되지 않았으므로 이번 주는 항상 partial.
        "assessment": "partial",
        "unstarted_nodes": unstarted,
        "unexpected_runtime_nodes": sorted(n for n in rt_idx if n not in exp),
    }
    w = scenario.observation_window_seconds
    if w is not None and w < 30 and scenario.scenario_type != "idle_baseline":
        cov["warning"] = "observation_window_seconds < 30 (정의서 D7 최소 관측 조건 미달)"
    return cov


def classify_analysis_mode(runtime_nodes_observed: int, static_evidence_edges: int,
                           source_enriched: bool, provenance_linked: bool) -> str:
    """정의서 D3. hybrid 는 ①런타임>0 ②정적 근거>0 ③워크스페이스·해시 연결 셋 다일 때만."""
    if runtime_nodes_observed > 0 and static_evidence_edges > 0 and provenance_linked:
        return "hybrid_static_runtime"
    if runtime_nodes_observed > 0:
        return "runtime_observed_only"
    if source_enriched:
        return "static_source_enriched"
    return "static_metadata_only"


# ---------------------------------------------------------------------------
# 출력
# ---------------------------------------------------------------------------
def fmt_rate(x):
    return "—" if x is None else f"{x:.2f}"


def to_markdown(report: dict) -> str:
    sc, cov, prov = report["scenario"], report["coverage"], report["provenance"]
    L = [f"# 정적↔런타임 대조 결과 — `{sc}`", ""]
    L.append("## 주 표 — 시나리오 내 관측 일치율 (strict, 괄호는 lenient)")
    L.append("")
    L.append("| 근거 | 정적 엣지 | 범위 내 | 판정 가능 | CONFIRMED | 미관측 | 일치율 |")
    L.append("| --- | --- | --- | --- | --- | --- | --- |")
    for g, r in report["summary"].items():
        conf = f"{r['confirmed_strict']}" + (f" ({r['confirmed_lenient']})" if r['confirmed_lenient'] != r['confirmed_strict'] else "")
        rt = fmt_rate(r["confirmation_rate_strict"])
        if r["confirmation_rate_lenient"] != r["confirmation_rate_strict"]:
            rt += f" (lenient {fmt_rate(r['confirmation_rate_lenient'])})"
        name = f"**{g}**" if g == "계" else f"`{g}`"
        L.append(f"| {name} | {r['static_edges']} | {r['in_scope']} | {r['decidable']} | {conf} | {r['not_observed']} | {rt} |")
    L.append("")
    tot = report["summary"].get("계", {})
    reasons = tot.get("unknown_reasons", {})
    L.append("## 보조 표")
    L.append("")
    L.append("|  | 건수 |")
    L.append("| --- | --- |")
    L.append(f"| `basename_fallback`으로만 확정된 엣지 | {tot.get('match_methods', {}).get(M_BASENAME, 0)} |")
    L.append(f"| `RUNTIME_ONLY` (정적 그래프가 다룬 패키지) | {len(report['runtime_only'])} |")
    L.append(f"| (참고) RUNTIME_ONLY — 정적 그래프에 없는 패키지(시뮬레이터 등) | {len(report.get('runtime_only_outside_static_packages', []))} |")
    for r in (R_MAPPING, R_NOT_STARTED, R_SCOPE):
        L.append(f"| `{r}` | {reasons.get(r, 0)} |")
    L.append(f"| (참고) RUNTIME_ONLY 계산에서 제외한 ROS 인프라 endpoint | {report['runtime_only_infra_skipped']} |")
    si = report["static_input"]
    L.append(f"| (참고) 정적 인터페이스 엣지 중 패키지 단위(pkg:) 엣지 | {si.get('package_level_edges', 0)} |")
    L.append(f"| (주의) 인터페이스 엣지인데 출발 노드를 해석 못 해 뺀 것 | {si.get('unparsed_interface_edges', 0)} |")
    L.append("")
    if tot.get("match_methods"):
        L.append("match_method 분해: " + ", ".join(f"`{k}` {v}" for k, v in sorted(tot["match_methods"].items())))
        L.append("")
    if report["runtime_only"]:
        L.append("### RUNTIME_ONLY 목록 (정적 분석이 놓친 endpoint)")
        L.append("")
        for x in report["runtime_only"]:
            L.append(f"- `{x['runtime_node']}` {x['kind']} `{x['runtime_interface']}`" + (f" — {x['note']}" if x['note'] else ""))
        L.append("")
    L.append("## 병기 (반드시 표와 함께 인용)")
    L.append("")
    L.append("```")
    L.append(f"시나리오: {sc}")
    L.append(f"node_activation_coverage {fmt_rate(cov['node_activation_coverage'])} / "
             f"interface_activation_coverage {fmt_rate(cov['interface_activation_coverage'])} / "
             f"scenario_coverage {fmt_rate(cov['scenario_coverage'])} / assessment {cov['assessment']}")
    L.append(f"observation_window_seconds: {cov['observation_window_seconds']}")
    L.append(f"unstarted_nodes: {cov['unstarted_nodes']}")
    for k, v in prov.items():
        L.append(f"{k}: {v}")
    L.append("```")
    if cov.get("warning"):
        L.append("")
        L.append(f"> ⚠ {cov['warning']}")
    L.append("")
    L.append("표기 규칙: '정확도'가 아니라 '시나리오 내 관측 일치율'. 미관측은 REFUTED가 아니라 UNKNOWN(`not_observed_in_partial_capture`).")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def run(static_path: Path, runtime_path: Path, mapping_path: Path,
        scenario_path: Path | None, keep_infra: bool = False,
        remappings_path: Path | None = None) -> dict:
    static = load_json(static_path)
    runtime = load_json(runtime_path)
    mapping = {norm_name(k): v for k, v in load_json(mapping_path).items() if v}
    scenario = load_scenario(scenario_path)

    static_edges, static_info = load_static_edges(static)
    rt_idx = runtime_index(runtime)
    remap = build_remap((runtime.get("remappings") or []) + (static.get("remappings") or []))
    if remappings_path:
        remap.update(build_remap(load_json(remappings_path)))  # 노드·방향 한정 항목이 같은 키를 덮어씀

    if not scenario.expected_nodes:
        # 시나리오 선언이 없으면 범위를 판단할 근거가 없다 → 모든 엣지가 out_of_scope 가 되는 것을 막기 위해
        # 런타임에 뜬 노드를 expected 로 간주하되, 결과에 그 사실을 남긴다.
        scenario.expected_nodes = sorted(rt_idx)
        scenario.raw["_expected_nodes_defaulted_to_runtime"] = True

    results = [label_edge(e, rt_idx, scenario, mapping, remap) for e in static_edges]
    package_scope = static_package_scope(static, static_edges)
    static_info["declared_packages"] = sorted(package_scope)
    static_info["runtime_only_scope_basis"] = "all declared CRG/interface-graph packages"
    runtime_only, runtime_only_outside, infra_skipped = find_runtime_only(rt_idx, static_edges, mapping, remap,
                                                    scenario.namespace_map, keep_infra, package_scope)
    grades = Counter(e.grade for e in static_edges)
    source_enriched = any(g.startswith("source") or g.startswith("static_source") for g in grades)
    report = {
        "schema_version": "reconcile-1.2",
        "scenario": scenario.name,
        "definition_doc": "PBL 은아 - 대조 판정 정의서 (2026-09-29)",
        "provenance": {
            "static_sha256": sha256_of(static_path),
            "runtime_sha256": sha256_of(runtime_path),
            "mapping_sha256": sha256_of(mapping_path),
            "scenario_sha256": sha256_of(scenario_path),
            "remappings_sha256": sha256_of(remappings_path),
            "static_path": str(static_path),
            "runtime_path": str(runtime_path),
        },
        "static_input": {**static_info, "interface_edges": len(static_edges), "grades": dict(grades)},
        "runtime_nodes_observed": len(rt_idx),
        "analysis_mode_if_combined": classify_analysis_mode(
            len(rt_idx), len(static_edges), source_enriched, provenance_linked=True),
        "coverage": compute_coverage(scenario, rt_idx),
        "summary": summarize(results),
        "runtime_only": runtime_only,
        "runtime_only_outside_static_packages": runtime_only_outside,
        "runtime_only_infra_skipped": infra_skipped,
        "edges": [asdict(r) for r in results],
        "notes": [n for n in [
            "expected_nodes 미선언 → 런타임 노드를 expected 로 간주함" if scenario.raw.get("_expected_nodes_defaulted_to_runtime") else None,
        ] if n],
    }
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--static", required=True, type=Path, help="정적 그래프 (stage5 --graph-output 결과 권장)")
    ap.add_argument("--runtime", required=True, type=Path, help="collect_runtime_graph.py 출력")
    ap.add_argument("--mapping", required=True, type=Path, help="검증된 node_package_map.json")
    ap.add_argument("--scenario", type=Path, help="capture metadata (yaml/json)")
    ap.add_argument("--output", type=Path, help="결과 JSON 경로")
    ap.add_argument("--markdown", type=Path, help="결과 표 Markdown 경로")
    ap.add_argument("--remappings", type=Path, help="노드·방향별 remapping (세연 effective_remappings.json 형식)")
    ap.add_argument("--keep-infra", action="store_true", help="/rosout·파라미터 서비스도 RUNTIME_ONLY 로 셈")
    a = ap.parse_args(argv)

    report = run(a.static, a.runtime, a.mapping, a.scenario, a.keep_infra, a.remappings)
    md = to_markdown(report)
    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if a.markdown:
        a.markdown.parent.mkdir(parents=True, exist_ok=True)
        a.markdown.write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
