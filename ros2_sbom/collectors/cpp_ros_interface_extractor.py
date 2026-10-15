"""
ros2_sbom/collectors/cpp_ros_interface_extractor.py

정적 ROS interface 추출기 — C++ 지원 (세연, 2순위 축2).

static_ros_interface_extractor(Python AST) 의 C++ 대응물이다. 실제 Nav2 는 C++
중심이라 Python 추출기로는 explicit interface 가 0 이고 도달성이 keyword 추론
100% 가 된다(measure_real_nav2 실측). 이 모듈은 .cpp/.hpp 소스에서 pub/sub/
service/client/action 을 정규식으로 추출해 그 공백을 메운다.

핵심 제약 (C++ 특성):
    Python fixture:  create_publisher('/cmd_vel')        → 토픽이 리터럴, 한 줄
    실제 Nav2 C++:   create_publisher<Twist>(cmd_vel_topic)  → 타입은 리터럴, 토픽은 변수
                     declare_parameter("...", ParameterValue("cmd_vel"))  → 실제 이름은 분리
    따라서 추출을 계층화한다:
      - Tier 1 (항상): 메시지 타입 <geometry_msgs::msg::Twist> — 템플릿 리터럴이라 확실.
      - Tier 2 (일부): 호출 인자의 문자열 리터럴 토픽.
    토픽이 변수면 tier='type_only'(타입만), 리터럴이면 tier='literal'(토픽까지).
    파라미터 기본값 해소(Tier 3)는 별도 스프린트.

한계:
    - 정규식 best-effort. 템플릿 메타프로그래밍/매크로 전개는 다루지 않는다.
    - 반환 포맷은 Python 추출기와 호환(같은 필드) + message_types/interfaces 추가.
"""

from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any

# create_<X> 호출 종류 -> runtime_graph 필드
_CALL_KIND = {
    "publisher": "publishers",
    "subscription": "subscribers",
    "service": "services",
    "client": "service_clients",
}
# rclcpp_action::create_<server|client>
_ACTION_KIND = {
    "server": "action_servers",
    "client": "action_clients",
}
_FIELDS = ("publishers", "subscribers", "services", "service_clients",
           "action_servers", "action_clients")

# Keep call direction and extraction tier after merging into Stage 2.  The
# legacy flat fields alone cannot distinguish a C++ source call from runtime
# observation.
_INTERFACE_META = {
    "publishers": ("topic", "publish"),
    "subscribers": ("topic", "subscribe"),
    "services": ("service", "provide"),
    "service_clients": ("service", "call"),
    "action_servers": ("action", "provide"),
    "action_clients": ("action", "call"),
}

# create_publisher< geometry_msgs::msg::Twist > — 종류와 메시지 타입 캡처
_CALL_RE = re.compile(
    r"create_(publisher|subscription|service|client)\s*<\s*([A-Za-z_][\w:]*)\s*>"
)
_ACTION_RE = re.compile(
    r"rclcpp_action::create_(server|client)\s*<\s*([A-Za-z_][\w:]*)\s*>"
)
# 노드명: rclcpp::Node("x") / nav2_util::LifecycleNode("x")
_NODE_RE = re.compile(r"\b[A-Za-z_]*Node\s*\(\s*\"([^\"]+)\"")
# 문자열 리터럴 (첫 인자 토픽 탐색용)
_STR_RE = re.compile(r"\"([^\"]*)\"")

# Tier 3: declare_parameter("<name>_topic", ParameterValue("<default>"))
#   토픽이 파라미터 변수라 create_*<T>(var) 로는 이름을 못 뽑을 때, 파라미터 기본값에서
#   실제 토픽 이름을 회수한다. 파라미터명이 topic 을 포함하는 것만(오탐 방지).
_PARAM_TOPIC_RE = re.compile(
    r'"([A-Za-z_]\w*topic\w*)"\s*,\s*rclcpp::ParameterValue\s*\(\s*"([^"]+)"'
)
# 플레이스홀더 기본값(실제 토픽 아님)
_PARAM_PLACEHOLDER = {"dummy_topic", "topic", "test_topic"}

# template<typename ActionT, class SrvT> → 제네릭 파라미터 이름 수집
_TEMPLATE_DECL_RE = re.compile(r"template\s*<([^>]*)>")
_TEMPLATE_PARAM_RE = re.compile(r"\b(?:typename|class)\s*(?:\.\.\.\s*)?([A-Za-z_]\w*)")
# using ClientT = nav2_msgs::action::NavigateToPose;  → 별칭 해소
_USING_RE = re.compile(r"\busing\s+([A-Za-z_]\w*)\s*=\s*([\w:]+)\s*;")

# create 호출 뒤에서 토픽 리터럴을 찾을 최대 창(문자). 문장(;)까지가 원칙이나 안전상 상한.
_ARG_WINDOW = 400


def build_type_scope(texts: list[str]) -> tuple[set[str], dict[str, str]]:
    """여러 소스(보통 한 패키지)에서 template 파라미터와 using 별칭을 모아 스코프를 만든다.

    선언(헤더)과 사용(.cpp)이 다른 파일에 있는 경우가 흔하므로 파일 단위로는
    `create_client<ClientT>` 의 ClientT 를 해소할 수 없다. 패키지 단위로 올린다.
    """
    params: set[str] = set()
    aliases: dict[str, str] = {}
    for t in texts:
        code = _strip_comments(t)
        params |= _collect_template_params(code)
        aliases.update(_collect_using_aliases(code))
    return params, aliases


def extract_from_cpp_source(
    text: str,
    scope: tuple[set[str], dict[str, str]] | None = None,
) -> dict[str, Any]:
    """C++ 소스 문자열에서 인터페이스/노드명/메시지타입을 추출.

    scope: (template_params, using_map). 패키지 단위로 미리 모은 타입 스코프.
           선언이 다른 파일(헤더)에 있는 제네릭/별칭을 해소하기 위함. 파일 로컬
           수집분과 합쳐 쓰며, 파일 로컬 using 이 우선한다.

    반환:
        {
          node_name, publishers, subscribers, services, service_clients,
          action_servers, action_clients,   # ← 리터럴 토픽 이름만(Python 호환)
          message_types,                      # ← Tier1: 제네릭 제외한 실제 메시지 타입
          generic_types,                      # ← template 파라미터로 판명된 이름
          interfaces,                         # ← 레코드(kind/topic/message_type/tier/generic)
        }
    """
    result: dict[str, Any] = {f: [] for f in _FIELDS}
    result["node_name"] = None
    result["message_types"] = []
    result["generic_types"] = []
    result["param_topics"] = []       # Tier3: 파라미터 기본값에서 회수한 토픽 이름
    result["interfaces"] = []

    code = _strip_comments(text)  # 주석 속 create_* 오탐 방지 (문자열 리터럴은 보존)

    # Tier3: declare_parameter 의 *_topic 기본값 회수 (방향 미상 → 별도 필드)
    for pm in _PARAM_TOPIC_RE.finditer(code):
        default = pm.group(2)
        if default in _PARAM_PLACEHOLDER or not is_valid_topic(default):
            continue
        if default not in result["param_topics"]:
            result["param_topics"].append(default)

    # 파일 로컬 수집 + 패키지 스코프 병합. 같은 이름(예: ActionT)이 어떤 패키지에선
    # template 파라미터, 다른 곳에선 using 별칭일 수 있으므로 스코프를 함께 본다.
    template_params = _collect_template_params(code)
    using_map = _collect_using_aliases(code)
    if scope is not None:
        scope_params, scope_aliases = scope
        template_params = template_params | scope_params
        using_map = {**scope_aliases, **using_map}  # 파일 로컬 using 우선

    m = _NODE_RE.search(code)
    if m:
        result["node_name"] = m.group(1)

    # `rclcpp_action::create_client<T>` 는 _ACTION_RE 와 _CALL_RE 가 모두 매칭한다
    # (_CALL_RE 의 create_client 가 접두사를 안 보기 때문). 그대로 두면 하나의 액션
    # 클라이언트가 action_clients + service_clients 로 이중 계수된다.
    # 액션 매치 구간을 먼저 기록해 두고, 그 안에서 시작하는 _CALL_RE 매치는 건너뛴다.
    action_spans = [(m.start(), m.end()) for m in _ACTION_RE.finditer(code)]

    def _covered_by_action(pos: int) -> bool:
        return any(start <= pos < end for start, end in action_spans)

    for regex, kind_map in ((_CALL_RE, _CALL_KIND), (_ACTION_RE, _ACTION_KIND)):
        for match in regex.finditer(code):
            if regex is _CALL_RE and _covered_by_action(match.start()):
                continue  # rclcpp_action::create_client → 액션으로만 계수
            field = kind_map[match.group(1)]
            raw_type = match.group(2)
            # using 별칭이면 실제 타입으로 해소. 그 외 template 파라미터면 제네릭.
            msg_type = using_map.get(raw_type, raw_type)
            generic = raw_type not in using_map and raw_type in template_params
            topic = _first_string_after(code, match.end())

            if generic:
                if msg_type not in result["generic_types"]:
                    result["generic_types"].append(msg_type)
            elif msg_type not in result["message_types"]:
                result["message_types"].append(msg_type)

            if topic is not None:
                if topic not in result[field]:
                    result[field].append(topic)
                tier = "literal"
            else:
                tier = "type_only"

            result["interfaces"].append({
                "kind": field,
                "topic": topic,
                "message_type": msg_type,
                "tier": tier,
                "generic": generic,
            })

    return result


def _collect_template_params(code: str) -> set[str]:
    """`template<typename ActionT, class SrvT>` 의 파라미터 이름을 모은다.

    이 이름들은 실제 ROS 메시지 타입이 아니라 제네릭 자리표시자다. 헬퍼 템플릿의
    create_client<ActionT> 를 메시지 타입으로 세면 타입 수가 부풀려진다.
    """
    params: set[str] = set()
    for decl in _TEMPLATE_DECL_RE.finditer(code):
        params.update(_TEMPLATE_PARAM_RE.findall(decl.group(1)))
    return params


def _collect_using_aliases(code: str) -> dict[str, str]:
    """`using ClientT = nav2_msgs::action::NavigateToPose;` → {ClientT: 실제타입}."""
    return {m.group(1): m.group(2) for m in _USING_RE.finditer(code)}


def _first_string_after(code: str, pos: int) -> str | None:
    """create_* 호출 위치(pos) 뒤 문장 범위에서 첫 문자열 리터럴(=토픽)을 찾는다.

    토픽이 변수면(리터럴 없음) None 을 반환 → Tier1(타입만).
    중첩 괄호/람다 인자를 정규식으로 균형 맞추지 않고, 문장 종료(;) 또는 창 상한까지의
    '첫 문자열'만 본다. create 호출에서 토픽은 항상 첫 인자라 이 방식으로 충분.
    """
    end = code.find(";", pos)
    if end == -1 or end - pos > _ARG_WINDOW:
        end = pos + _ARG_WINDOW
    window = code[pos:end]
    m = _STR_RE.search(window)
    return m.group(1) if m else None


def _strip_comments(text: str) -> str:
    """// 줄주석과 /* */ 블록주석을 제거하되, 문자열 리터럴 안의 //, /* 는 보존.

    문자열 안 URL("http://...") 이 주석으로 오인돼 코드가 깨지는 것을 막는 작은 상태기계.
    """
    out: list[str] = []
    i, n = 0, len(text)
    in_str = False       # " ... "
    in_char = False      # ' ... '
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""

        if in_str:
            out.append(c)
            if c == "\\" and nxt:            # 이스케이프: 다음 문자 그대로 통과
                out.append(nxt); i += 2; continue
            if c == '"':
                in_str = False
            i += 1; continue
        if in_char:
            out.append(c)
            if c == "\\" and nxt:
                out.append(nxt); i += 2; continue
            if c == "'":
                in_char = False
            i += 1; continue

        # 주석 시작?
        if c == "/" and nxt == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if c == "/" and nxt == "*":
            i += 2
            while i < n and not (text[i] == "*" and i + 1 < n and text[i + 1] == "/"):
                i += 1
            i += 2
            out.append(" ")
            continue

        # 문자열/문자 리터럴 시작?
        if c == '"':
            in_str = True; out.append(c); i += 1; continue
        if c == "'":
            in_char = True; out.append(c); i += 1; continue

        out.append(c)
        i += 1

    return "".join(out)


# ---------------------------------------------------------------------------
# 패키지 / stage2 단위 (static_ros_interface_extractor 미러링)
#
# 설계 결정(제안2): C++ 은 파일≠노드(node->create_publisher 로 노드가 딴 파일에
# 있음) 이므로 노드명을 추적하지 않고 '패키지 단위'로 인터페이스를 귀속한다.
# vd_graph 가 이미 패키지에서 interface 를 읽고(node_ids or {pkg_id}) 있으므로
# 노드명은 best-effort 메타데이터로만 둔다.
# ---------------------------------------------------------------------------

_TEST_MARKERS = ("/test", "/tests", "/example", "/examples", "benchmark", "/gtest")
_TOPIC_RE = re.compile(r"~?/?[A-Za-z][A-Za-z0-9_/]*$")


def _is_test_only_package_name(name: object) -> bool:
    normalized = str(name or "").strip().lower().replace("-", "_")
    return (
        normalized.startswith(("test_", "tests_"))
        or normalized.endswith(("_test", "_tests"))
    )

# publishers/subscribers/... → vd_graph 가 읽는 runtime_surface 키
_MERGE_KEY_MAP = {
    "publishers": "published_topics",
    "subscribers": "subscriptions",
    "services": "services",
    "service_clients": "service_clients",
    "action_servers": "action_servers",
    "action_clients": "action_clients",
}


def is_valid_topic(name: str | None) -> bool:
    """토픽 문법 통과 + 연결조각(_로 시작/끝) 배제. 노이즈('_updates','clear_around_') 방지."""
    if not name or name.startswith("_") or name.endswith("_"):
        return False
    return bool(_TOPIC_RE.fullmatch(name))


def _is_test_path(path: Path) -> bool:
    s = str(path).lower()
    return any(m in s for m in _TEST_MARKERS)


def _normalize_topic(name: str) -> str:
    """상대 토픽 이름(cmd_vel)을 절대(/cmd_vel)로. critical_interfaces(절대)와 매칭되게.

    주의: root 네임스페이스 가정. 네임스페이스가 있으면 실제론 /ns/cmd_vel 이므로
    완전한 매칭은 vd_graph 의 base-name 매칭(match_base_name)이 필요하다(후속/재희 조율).
    """
    return name if name.startswith("/") else "/" + name


def _resolve_source_dir(pkg: dict[str, Any], src_root: Path | None) -> Path | None:
    """패키지 소스 디렉터리 추정.

    1) src_root/<name> (평면 배치)
    2) plugin_xml 부모 중 name 일치
    3) src_root 하위에서 package.xml 을 가진 <name> 디렉터리 재귀 탐색
       (예: dwb_core 는 nav2_dwb_controller/dwb_core 에 중첩돼 있음 — 이걸 놓쳐
        recall 이 낮아졌다). package.xml 로 확인해 우연한 동명 디렉터리 오탐 방지.
    """
    name = pkg.get("name", "")
    if not name:
        return None
    if src_root is not None:
        cand = src_root / name
        if (cand / "package.xml").is_file() or cand.is_dir():
            return cand
    rs = pkg.get("runtime_surface", {}) or {}
    for x in rs.get("plugin_xml_files", []) or []:
        for parent in Path(str(x)).parents:
            if parent.name == name and parent.is_dir():
                return parent
    # 중첩 배치: package.xml 이 있는 <name> 디렉터리를 찾는다
    if src_root is not None and src_root.is_dir():
        for pkgxml in src_root.rglob("package.xml"):
            if pkgxml.parent.name == name:
                return pkgxml.parent
    return None


def _nested_package_dirs(srcdir: Path) -> list[Path]:
    """srcdir 하위의 '자식 패키지' 디렉터리(자체 package.xml 보유, srcdir 본인 제외).

    nav2_dwb_controller 는 dwb_core/dwb_critics/... 를 품은 메타 디렉터리다.
    rglob 하면 자식 소스까지 삼켜 인터페이스가 부모로 잘못 귀속된다. 자식 패키지
    경계에서 멈추기 위해 그 서브트리를 걷어낸다(자식은 자기 이름으로 따로 스캔됨).
    """
    out = []
    for pkgxml in srcdir.rglob("package.xml"):
        parent = pkgxml.parent
        if parent != srcdir:
            out.append(parent)
    return out


def _find_package_cpp_files(pkg: dict[str, Any], src_root: Path | None) -> list[Path]:
    """패키지의 C++ 소스 파일 목록. 우선 runtime_surface['cpp_files'](collector 채움),
    없으면 src_root 로 소스 디렉터리를 찾아 rglob(테스트 + 자식 패키지 서브트리 제외)."""
    if _is_test_only_package_name(pkg.get("name")):
        return []

    rs = pkg.get("runtime_surface", {}) or {}
    cpp_files = rs.get("cpp_files")
    if cpp_files:
        return [Path(str(p)) for p in cpp_files
                if str(p).endswith((".cpp", ".hpp", ".cc", ".h"))]
    srcdir = _resolve_source_dir(pkg, src_root)
    if srcdir is None:
        return []
    nested = _nested_package_dirs(srcdir)

    def _in_nested(f: Path) -> bool:
        return any(nd in f.parents for nd in nested)

    files = list(srcdir.rglob("*.cpp")) + list(srcdir.rglob("*.hpp"))
    return [f for f in files if not _is_test_path(f) and not _in_nested(f)]


def extract_package_cpp(pkg: dict[str, Any],
                        src_root: Path | str | None = None) -> dict[str, Any] | None:
    """한 stage2 패키지의 모든 C++ 소스에서 인터페이스를 '패키지 단위'로 집계.

    - 리터럴 토픽(tier=literal)만 flat 필드에 넣는다(실제 이름 확보 → 도달성 사용 가능).
      type_only(타입만)는 토픽명이 없어 병합 대상 아님(type→interface 매핑은 후속).
    - node 는 처음 발견한 노드명 or /<package> (메타데이터, 도달성에 필수 아님).
    반환 포맷은 static_ros_interface_extractor.extract_package 와 호환(+message_types).
    """
    root = Path(src_root) if isinstance(src_root, str) else src_root
    files = _find_package_cpp_files(pkg, root)
    if not files:
        return None

    agg: dict[str, list[str]] = {f: [] for f in _FIELDS}
    node_name: str | None = None
    message_types: list[str] = []
    param_topics: list[str] = []
    cpp_interfaces: list[dict[str, Any]] = []

    # 선언(헤더)과 사용(.cpp)이 갈리므로 패키지 전체에서 타입 스코프를 먼저 모은다.
    texts: list[str] = []
    for path in files:
        try:
            texts.append(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    scope = build_type_scope(texts)

    for text in texts:
        info = extract_from_cpp_source(text, scope=scope)
        node_name = node_name or info["node_name"]
        for t in info["message_types"]:   # 제네릭(template 파라미터)은 이미 제외됨
            if t not in message_types:
                message_types.append(t)
        for t in info["param_topics"]:    # Tier3: 파라미터 기본값 회수 토픽
            if t not in param_topics:
                param_topics.append(t)
        for iface in info["interfaces"]:
            field = iface["kind"]
            topic = iface["topic"]
            if iface["tier"] == "literal" and is_valid_topic(topic):
                if topic not in agg[field]:
                    agg[field].append(topic)

            interface_kind, direction = _INTERFACE_META[field]
            record = {
                "kind": interface_kind,
                "direction": direction,
                "topic": _normalize_topic(topic) if topic else None,
                "message_type": iface["message_type"],
                "tier": iface["tier"],
                "generic": bool(iface["generic"]),
            }
            if record not in cpp_interfaces:
                cpp_interfaces.append(record)

    # 이미 리터럴로 잡힌 토픽은 param_topics 에서 중복 제거
    literal_all = {t for f in _FIELDS for t in agg[f]}
    param_topics = [t for t in param_topics if t not in literal_all]

    if not cpp_interfaces and not param_topics:
        return None

    pkg_name = pkg.get("name", "")
    node = {"package": pkg_name, "node": node_name or f"/{pkg_name}",
            "message_types": message_types,
            "param_default_topics": param_topics}   # Tier3, 방향 미상
    node.update(agg)
    node["cpp_interfaces"] = cpp_interfaces
    node["type_only_interfaces"] = [
        interface for interface in cpp_interfaces if interface["tier"] == "type_only"
    ]
    return node


def extract_static_graph_cpp(stage2: dict[str, Any],
                             src_root: Path | str | None = None) -> dict[str, Any]:
    """stage2 전체 → runtime_graph.json 포맷(C++ 정적 추출). extract_static_graph 의 C++ 짝."""
    nodes = []
    for pkg in stage2.get("packages", []):
        if isinstance(pkg, dict):
            node = extract_package_cpp(pkg, src_root)
            if node:
                nodes.append(node)
    return {"nodes": nodes, "remappings": [], "source": "static_cpp_source_call"}


def merge_cpp_into_stage2(stage2: dict[str, Any],
                          src_root: Path | str | None = None) -> dict[str, Any]:
    """C++ 정적 추출(리터럴 토픽)을 각 패키지 runtime_surface 에 병합(사본 반환).

    static_ros_interface_extractor.merge_into_stage2 의 C++ 대응. 같은 키로 병합하므로
    vd_graph 는 무수정으로 이 인터페이스를 패키지 단위 도달성 근거로 사용한다.
    """
    merged = copy.deepcopy(stage2)
    for pkg in merged.get("packages", []):
        if not isinstance(pkg, dict):
            continue
        node = extract_package_cpp(pkg, src_root)
        if not node:
            continue
        surface = pkg.setdefault("runtime_surface", {})
        for src_field, dst_key in _MERGE_KEY_MAP.items():
            values = node.get(src_field, [])
            if values:
                existing = surface.get(dst_key, []) or []
                combined = [_normalize_topic(str(v)) for v in list(existing) + list(values)]
                surface[dst_key] = list(dict.fromkeys(combined))
        # Preserve C++ provenance in addition to the legacy lists.  VDGraph
        # consumes these records first, retaining SOURCE_CALL (0.9) rather than
        # silently treating static source evidence as runtime EXPLICIT (1.0).
        for key in ("cpp_interfaces", "type_only_interfaces"):
            records = node.get(key, [])
            if not records:
                continue
            existing = [item for item in surface.get(key, []) or [] if isinstance(item, dict)]
            for record in records:
                if record not in existing:
                    existing.append(record)
            surface[key] = existing
        param_topics = node.get("param_default_topics", [])
        if param_topics:
            existing = surface.get("param_default_topics", []) or []
            surface["param_default_topics"] = list(dict.fromkeys(
                list(existing) + [_normalize_topic(str(topic)) for topic in param_topics]
            ))
    return merged
 