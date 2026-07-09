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
    _strip_comments,
)

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "experiments" / "d2" / "fixtures" / "cpp"
GROUND_TRUTH = json.loads((FIXTURE_DIR / "cpp_ground_truth.json").read_text())


def _run_fixture(fx: dict) -> dict:
    """fixture 의 cpp_files 를 합쳐 추출 결과를 낸다."""
    result = None
    for rel in fx["cpp_files"]:
        text = (FIXTURE_DIR / rel).read_text()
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
