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

import re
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

# create 호출 뒤에서 토픽 리터럴을 찾을 최대 창(문자). 문장(;)까지가 원칙이나 안전상 상한.
_ARG_WINDOW = 400


def extract_from_cpp_source(text: str) -> dict[str, Any]:
    """C++ 소스 문자열에서 인터페이스/노드명/메시지타입을 추출.

    반환:
        {
          node_name, publishers, subscribers, services, service_clients,
          action_servers, action_clients,   # ← 리터럴 토픽 이름만(Python 호환)
          message_types,                      # ← Tier1: 발견된 모든 메시지 타입
          interfaces,                         # ← 풍부한 레코드(kind/topic/message_type/tier)
        }
    """
    result: dict[str, Any] = {f: [] for f in _FIELDS}
    result["node_name"] = None
    result["message_types"] = []
    result["interfaces"] = []

    code = _strip_comments(text)  # 주석 속 create_* 오탐 방지 (문자열 리터럴은 보존)

    m = _NODE_RE.search(code)
    if m:
        result["node_name"] = m.group(1)

    for regex, kind_map in ((_CALL_RE, _CALL_KIND), (_ACTION_RE, _ACTION_KIND)):
        for match in regex.finditer(code):
            field = kind_map[match.group(1)]
            msg_type = match.group(2)
            topic = _first_string_after(code, match.end())

            if msg_type not in result["message_types"]:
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
            })

    return result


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
