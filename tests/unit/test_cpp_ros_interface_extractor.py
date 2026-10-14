"""
tests/unit/test_cpp_ros_interface_extractor.py

C++ 인터페이스 추출기(cpp_ros_interface_extractor) 단위 테스트.
experiments/d2/fixtures/cpp/ 의 fixture 4종을 cpp_ground_truth.json 기대값으로 채점한다.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ros2_sbom.collectors.cpp_ros_interface_extractor import (
    extract_from_cpp_source,
    extract_package_cpp,
    merge_cpp_into_stage2,
    is_valid_topic,
    _strip_comments,
)

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "experiments" / "d2" / "fixtures" / "cpp"
GROUND_TRUTH = json.loads((FIXTURE_DIR / "cpp_ground_truth.json").read_text(encoding="utf-8"))


def _run_fixture(fx: dict) -> dict:
    """fixture 의 cpp_files 를 합쳐 추출 결과를 낸다."""
    result = None
    for rel in fx["cpp_files"]:
        text = (FIXTURE_DIR / rel).read_text(encoding="utf-8")
        result = extract_from_cpp_source(text)
    return result


@pytest.mark.parametrize("fx", GROUND_TRUTH["fixtures"], ids=lambda f: f["name"])
def test_fixture_extraction(fx: dict) -> None:
    """각 fixture 가 기대한 노드명/메시지타입/리터럴토픽을 추출하는지 채점."""
    got = _run_fixture(fx)

    # 1) 노드명
    assert got["node_name"] == fx["expected_node"], (
        f"{fx['name']}: 노드명 불일치")

    # 2) 메시지 타입(Tier1) — 항상 맞아야 함
    assert sorted(got["message_types"]) == sorted(fx["expected_message_types"]), (
        f"{fx['name']}: 메시지 타입 불일치")

    # 3) 리터럴 토픽(Tier2) — tier='literal' 인 것만 flat 리스트에 있어야 함
    for kind, exp_key in (("publishers", "expected_publishers"),
                          ("subscribers", "expected_subscribers")):
        literal_topics = sorted(
            e["topic"] for e in fx[exp_key] if e["tier"] == "literal")
        assert sorted(got[kind]) == literal_topics, (
            f"{fx['name']}: {kind} 리터럴 토픽 불일치")


def test_param_topic_is_type_only() -> None:
    """파라미터화 토픽(publisher_param)은 타입만 잡히고 flat publishers 는 비어야 한다."""
    fx = next(f for f in GROUND_TRUTH["fixtures"] if f["name"] == "cpp_publisher_param")
    got = _run_fixture(fx)
    assert got["message_types"] == ["geometry_msgs::msg::Twist"]
    assert got["publishers"] == []          # 토픽이 변수라 리터럴 없음
    iface = got["interfaces"][0]
    assert iface["tier"] == "type_only"
    assert iface["topic"] is None


def test_comment_call_not_matched() -> None:
    """주석 안의 create_publisher 는 절대 추출되면 안 된다(오탐 함정)."""
    fx = next(f for f in GROUND_TRUTH["fixtures"] if f["name"] == "cpp_subscription")
    got = _run_fixture(fx)
    assert got["publishers"] == []          # 주석 속 create_publisher 무시
    assert got["subscribers"] == ["scan"]
    assert "geometry_msgs::msg::PolygonStamped" not in got["message_types"]


def test_no_interface_is_empty() -> None:
    """음성 대조군: create_* 없음 → 추출 0. 문자열 'cmd_vel' 함정에 안 걸려야 함."""
    fx = next(f for f in GROUND_TRUTH["fixtures"] if f["name"] == "cpp_no_interface")
    got = _run_fixture(fx)
    assert got["interfaces"] == []
    assert all(got[k] == [] for k in
               ("publishers", "subscribers", "services", "service_clients"))
    assert got["message_types"] == []


def test_multiline_call() -> None:
    """인자가 여러 줄에 걸친 create_subscription 도 잡아야 한다."""
    src = """
    class N : public rclcpp::Node {
      N() : rclcpp::Node("n") {
        sub_ = this->create_subscription<sensor_msgs::msg::LaserScan>(
            "scan",
            rclcpp::SensorDataQoS(),
            cb);
      }
    };
    """
    got = extract_from_cpp_source(src)
    assert got["subscribers"] == ["scan"]
    assert got["message_types"] == ["sensor_msgs::msg::LaserScan"]


def test_strip_comments_preserves_string_urls() -> None:
    """문자열 안의 // 는 주석으로 오인돼 지워지면 안 된다."""
    src = 'std::string u = "http://example.com"; // real comment'
    out = _strip_comments(src)
    assert "http://example.com" in out
    assert "real comment" not in out


def test_syntax_garbage_is_safe() -> None:
    """파싱 불가능한 쓰레기 입력에도 예외 없이 빈 결과."""
    got = extract_from_cpp_source("<<<not c++ at all >>> {{{")
    assert got["interfaces"] == []
    assert got["node_name"] is None


# ---------------------------------------------------------------------------
# 패키지 단위 집계 / 병합 (제안2: 패키지 귀속)
# ---------------------------------------------------------------------------

def _pkg_with_cpp(name: str, rel_files: list[str]) -> dict:
    """fixture 파일을 cpp_files 로 가리키는 가짜 stage2 패키지."""
    return {
        "name": name,
        "runtime_surface": {"cpp_files": [str(FIXTURE_DIR / r) for r in rel_files]},
    }


def test_extract_package_cpp_aggregates_literal_topics() -> None:
    """여러 파일의 리터럴 토픽을 패키지 단위로 모은다. type_only 는 제외."""
    pkg = _pkg_with_cpp("nav2_demo", ["publisher_cmdvel.cpp", "subscription.cpp",
                                      "publisher_param.cpp"])
    node = extract_package_cpp(pkg)
    assert node is not None
    assert node["package"] == "nav2_demo"
    assert node["publishers"] == ["cmd_vel"]      # publisher_param(변수)은 제외됨
    assert node["subscribers"] == ["scan"]
    # 메시지 타입은 type_only 것도 포함(Tier1)
    assert "geometry_msgs::msg::Twist" in node["message_types"]
    assert "sensor_msgs::msg::LaserScan" in node["message_types"]


def test_extract_package_cpp_none_when_no_interface() -> None:
    """인터페이스 없는 패키지는 None."""
    pkg = _pkg_with_cpp("empty_pkg", ["no_interface.cpp"])
    assert extract_package_cpp(pkg) is None


def test_merge_cpp_into_stage2_writes_vdgraph_keys() -> None:
    """병합이 vd_graph 가 읽는 키(published_topics/subscriptions)로 들어간다."""
    stage2 = {"packages": [_pkg_with_cpp("nav2_demo",
                                         ["publisher_cmdvel.cpp", "subscription.cpp"])]}
    merged = merge_cpp_into_stage2(stage2)
    surface = merged["packages"][0]["runtime_surface"]
    # 병합 시 절대이름으로 정규화(critical_interfaces 매칭용)
    assert surface["published_topics"] == ["/cmd_vel"]
    assert surface["subscriptions"] == ["/scan"]
    assert surface["cpp_interfaces"] == [
        {
            "kind": "topic",
            "direction": "publish",
            "topic": "/cmd_vel",
            "message_type": "geometry_msgs::msg::Twist",
            "tier": "literal",
            "generic": False,
        },
        {
            "kind": "topic",
            "direction": "subscribe",
            "topic": "/scan",
            "message_type": "sensor_msgs::msg::LaserScan",
            "tier": "literal",
            "generic": False,
        },
    ]
    # 원본 불변(사본 반환)
    assert "published_topics" not in stage2["packages"][0]["runtime_surface"]


def test_merge_preserves_type_only_and_param_default_evidence() -> None:
    stage2 = {"packages": [_pkg_with_cpp("nav2_demo", ["publisher_param.cpp"])]}
    merged = merge_cpp_into_stage2(stage2)
    surface = merged["packages"][0]["runtime_surface"]

    assert "published_topics" not in surface
    assert surface["type_only_interfaces"] == [
        {
            "kind": "topic",
            "direction": "publish",
            "topic": None,
            "message_type": "geometry_msgs::msg::Twist",
            "tier": "type_only",
            "generic": False,
        }
    ]
    assert surface["param_default_topics"] == ["/cmd_vel"]


def test_merge_preserves_existing_interfaces() -> None:
    """기존 runtime_surface 인터페이스와 합쳐지고 중복 제거."""
    pkg = _pkg_with_cpp("nav2_demo", ["publisher_cmdvel.cpp"])
    pkg["runtime_surface"]["published_topics"] = ["odom", "cmd_vel"]
    merged = merge_cpp_into_stage2({"packages": [pkg]})
    topics = merged["packages"][0]["runtime_surface"]["published_topics"]
    # 절대이름 정규화 후 중복 제거 (기존 cmd_vel 과 신규 cmd_vel 이 /cmd_vel 로 합쳐짐)
    assert topics == ["/odom", "/cmd_vel"]


def test_is_valid_topic_filters_fragments() -> None:
    """연결조각/문법위반 배제, 정상 토픽 통과."""
    assert is_valid_topic("cmd_vel")
    assert is_valid_topic("/map_server/load_map")
    assert not is_valid_topic("_updates")         # 연결조각(앞)
    assert not is_valid_topic("clear_around_")    # 연결조각(뒤)
    assert not is_valid_topic("/")
    assert not is_valid_topic("")
    assert not is_valid_topic(None)


def test_action_client_not_double_counted_as_service_client() -> None:
    """rclcpp_action::create_client 는 action_clients 로만 계수된다.

    _CALL_RE 의 create_client 는 접두사를 보지 않으므로 _ACTION_RE 와 같은 구간을
    매칭한다. 방지하지 않으면 액션 클라이언트 하나가 service_clients 로도 잡혀
    이중 계수된다(실제 Nav2 에서 FP 9건의 원인이었다).
    """
    src = '''
    auto ac = rclcpp_action::create_client<nav2_msgs::action::NavigateToPose>(
        node, "navigate_to_pose");
    auto sc = node->create_client<nav2_msgs::srv::IsPathValid>("is_path_valid");
    '''
    got = extract_from_cpp_source(src)
    assert got["action_clients"] == ["navigate_to_pose"]
    assert got["service_clients"] == ["is_path_valid"]      # 액션이 섞이지 않음
    kinds = sorted(i["kind"] for i in got["interfaces"])
    assert kinds == ["action_clients", "service_clients"]   # 총 2건 (3건 아님)


def test_action_server_still_extracted() -> None:
    """create_server 는 _CALL_RE 대상이 아니므로 영향 없음."""
    src = 'rclcpp_action::create_server<nav2_msgs::action::Spin>(node, "spin", cb);'
    got = extract_from_cpp_source(src)
    assert got["action_servers"] == ["spin"]
    assert got["service_clients"] == []


def test_tier3_param_default_topic_recovered() -> None:
    """토픽이 변수라 리터럴로는 못 뽑아도, declare_parameter 기본값에서 회수한다."""
    src = '''
    nav2_util::declare_parameter_if_not_declared(
        node, "cmd_vel_out_topic", rclcpp::ParameterValue("cmd_vel"));
    node->get_parameter("cmd_vel_out_topic", cmd_vel_out_topic_);
    cmd_vel_pub_ = this->create_publisher<geometry_msgs::msg::Twist>(
        cmd_vel_out_topic_, 1);
    '''
    got = extract_from_cpp_source(src)
    # 리터럴로는 토픽 못 뽑음(변수) → publishers 비어야 정상
    assert got["publishers"] == []
    # 하지만 param 기본값에서 실제 토픽 회수
    assert "cmd_vel" in got["param_topics"]


def test_tier3_placeholder_and_nontopic_filtered() -> None:
    """dummy_topic 플레이스홀더와 non-topic 파라미터는 회수하지 않는다."""
    src = '''
    declare_parameter("costmap_topic", rclcpp::ParameterValue("dummy_topic"));
    declare_parameter("use_sim_time", rclcpp::ParameterValue(false));
    declare_parameter("robot_radius", rclcpp::ParameterValue(0.3));
    '''
    got = extract_from_cpp_source(src)
    assert got["param_topics"] == []       # dummy_topic 제외, 숫자/불린 파라미터 무시



def test_test_only_package_is_not_extracted() -> None:
    pkg = _pkg_with_cpp(
        "nav2_system_tests",
        ["publisher_cmdvel.cpp"],
    )
    assert extract_package_cpp(pkg) is None
