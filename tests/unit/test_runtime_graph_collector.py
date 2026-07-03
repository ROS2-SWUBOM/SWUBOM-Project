"""
tests/unit/test_runtime_graph_collector.py

runtime_graph collector 파서 단위 테스트 — 세연 담당.
실행 중 ROS 없이 저장된 `ros2 node info` 텍스트로 검증한다.
"""

from ros2_sbom.collectors.runtime_graph_collector import (
    build_runtime_graph,
    parse_node_info,
)


NODE_INFO = """/controller_server
  Subscribers:
    /parameter_events: rcl_interfaces/msg/ParameterEvent
    /plan: nav_msgs/msg/Path
  Publishers:
    /cmd_vel: geometry_msgs/msg/Twist
    /rosout: rcl_interfaces/msg/Log
  Service Servers:
    /controller_server/get_parameters: rcl_interfaces/srv/GetParameters
    /reset_controller: std_srvs/srv/Empty
  Service Clients:

  Action Servers:
    /follow_path: nav2_msgs/action/FollowPath
  Action Clients:
"""


def test_parse_filters_infra_and_extracts_interfaces():
    info = parse_node_info(NODE_INFO, "/controller_server")

    # 인프라(/parameter_events, /rosout, /..get_parameters)는 필터
    assert info["publishers"] == ["/cmd_vel"]
    assert info["subscribers"] == ["/plan"]
    assert info["services"] == ["/reset_controller"]
    assert info["action_servers"] == ["/follow_path"]
    assert info["service_clients"] == []
    assert info["action_clients"] == []


def test_keep_infra_when_disabled():
    info = parse_node_info(NODE_INFO, "/controller_server", filter_infra=False)
    assert "/parameter_events" in info["subscribers"]
    assert "/rosout" in info["publishers"]


def test_build_runtime_graph_shape_and_package_map():
    info = parse_node_info(NODE_INFO, "/controller_server")
    graph = build_runtime_graph([info], package_map={"/controller_server": "nav2_controller"})

    assert graph["source"] == "runtime_ros_graph"
    assert graph["remappings"] == []
    node = graph["nodes"][0]
    assert node["package"] == "nav2_controller"
    assert node["node"] == "/controller_server"
    assert node["publishers"] == ["/cmd_vel"]


def test_package_best_effort_without_map():
    info = parse_node_info(NODE_INFO, "/controller_server")
    graph = build_runtime_graph([info])
    assert graph["nodes"][0]["package"] == "controller_server"


def test_output_feeds_vd_graph_reachability():
    """collector 출력이 실제로 Stage 5 에서 도달 경로를 만드는지(계약 적합성)."""
    from ros2_sbom.impact.static import analyze_static_impact

    info = parse_node_info(NODE_INFO, "/controller_server")
    runtime_graph = build_runtime_graph([info], package_map={"/controller_server": "nav2_controller"})
    stage2 = {"packages": [{"name": "nav2_controller",
                            "runtime_surface": {"executables": ["controller_server"]}}]}
    findings = [{"report_id": "rg1", "finding_id": "x", "package_name": "nav2_controller",
                 "severity": "high", "confidence": 0.9}]
    config = {"interfaces": [{"name": "/cmd_vel", "kind": "topic",
                              "criticality": "critical", "weight": 1.0}]}

    report = analyze_static_impact(stage2, findings, config, runtime_graph=runtime_graph)
    result = report.packages["nav2_controller"][0]
    assert result.impact_status.value == "critical_interface_reachable"
    assert result.best_path.target_interface == "/cmd_vel"
