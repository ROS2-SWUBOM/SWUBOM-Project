"""
tests/unit/test_static_ros_interface_extractor.py

StaticROSInterfaceExtractor(문서 #12 보완) 단위 테스트 — 세연.
소스 문자열에서 publisher/subscriber/service/action 을 정적 추출하는지,
그리고 그 결과가 Stage 5 에서 실제 도달 경로(explicit, keyword 아님)를 만드는지.
"""

from ros2_sbom.collectors.static_ros_interface_extractor import (
    extract_from_source,
    extract_static_graph,
    merge_into_stage2,
)

SOURCE = '''
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist

class DriveNode(Node):
    def __init__(self):
        super().__init__("drive_output_node")
        self.pub = self.create_publisher(Twist, "/cmd_vel", 10)
        self.sub = self.create_subscription(Twist, "/plan", self.cb, 10)
        self.srv = self.create_service(Empty, "/reset_controller", self.on_reset)
'''


def test_extract_publisher_subscriber_service_and_node_name():
    info = extract_from_source(SOURCE)
    assert info["publishers"] == ["/cmd_vel"]
    assert info["subscribers"] == ["/plan"]
    assert info["services"] == ["/reset_controller"]
    assert info["node_name"] == "drive_output_node"


def test_non_literal_interface_is_skipped():
    src = "def f(node, topic):\n    node.create_publisher(T, topic, 10)\n"
    info = extract_from_source(src)
    assert info["publishers"] == []  # 변수명은 정적으로 못 딴다


def test_syntax_error_is_safe():
    assert extract_from_source("def bad(:\n").get("publishers") == []


def test_merge_into_stage2_populates_runtime_surface(tmp_path):
    src = tmp_path / "node.py"
    src.write_text(SOURCE, encoding="utf-8")
    stage2 = {"packages": [{
        "name": "drive_pkg",
        "install_metadata": {"install_path": str(tmp_path)},
        "runtime_surface": {"python_files": ["node.py"]},
    }]}

    merged = merge_into_stage2(stage2)
    surface = merged["packages"][0]["runtime_surface"]
    assert surface["published_topics"] == ["/cmd_vel"]
    assert surface["subscriptions"] == ["/plan"]
    assert surface["services"] == ["/reset_controller"]


def test_static_graph_feeds_reachability(tmp_path):
    """정적 추출 결과가 Stage 5 에서 explicit 도달 경로를 만드는지(계약 적합성)."""
    from ros2_sbom.impact.static import analyze_static_impact

    src = tmp_path / "node.py"
    src.write_text(SOURCE, encoding="utf-8")
    stage2 = {"packages": [{
        "name": "drive_pkg",
        "install_metadata": {"install_path": str(tmp_path)},
        "runtime_surface": {"python_files": ["node.py"]},
    }]}
    graph = extract_static_graph(stage2)  # runtime_graph 포맷
    assert graph["nodes"] and graph["nodes"][0]["publishers"] == ["/cmd_vel"]

    findings = [{"report_id": "st1", "finding_id": "x", "package_name": "drive_pkg",
                 "severity": "high", "confidence": 0.9}]
    config = {"interfaces": [{"name": "/cmd_vel", "kind": "topic",
                              "criticality": "critical", "weight": 1.0}]}
    report = analyze_static_impact(stage2, findings, config, runtime_graph=graph)
    result = report.packages["drive_pkg"][0]
    assert result.impact_status.value == "critical_interface_reachable"
    assert result.best_path.target_interface == "/cmd_vel"
    assert result.best_path.inferred_only is False  # keyword 아님 = 소스 근거
