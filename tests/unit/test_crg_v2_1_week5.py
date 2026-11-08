from copy import deepcopy

from ros2_sbom.impact.static import analyze_static_impact


def _stage2():
    return {
        "packages": [
            {
                "name": "nav2_bringup",
                "version": "1",
                "ecosystem": "ros",
                "purl": "pkg:generic/nav2_bringup@1",
                "resolved": True,
                "rosdep": {},
                "runtime_surface": {
                    "executables": [],
                    "libraries": [],
                    "launch_files": [],
                    "plugin_xml_files": [],
                    "plugin_libraries": [],
                    "python_files": [],
                },
            }
        ]
    }


def _critical_config():
    return {
        "interfaces": [
            {
                "name": "/cmd_vel",
                "kind": "topic",
                "criticality": "critical",
                "weight": 1.0,
            }
        ]
    }


def _finding(path, regions=None):
    value = {
        "report_id": "week5:hash_mismatch",
        "finding_id": "hash_mismatch",
        "package_name": "nav2_bringup",
        "severity": "high",
        "confidence": 0.95,
        "affected_files": [path],
    }
    if regions:
        value["affected_regions"] = regions
    return value


def _result(report):
    return report.packages["nav2_bringup"][0]


def test_nav2_params_reaches_velocity_smoother_cmd_vel():
    config = _critical_config()
    config["artifact_consumer_map"] = {
        "mappings": [
            {
                "basename": "nav2_params.yaml",
                "consumer_package": "nav2_velocity_smoother",
                "consumer_node": "/velocity_smoother",
                "confidence": 1.0,
            }
        ]
    }
    runtime = {
        "source": "week5_live_ros_graph",
        "capture": {
            "coverage": "partial",
            "missing_components": [],
        },
        "nodes": [
            {
                "package": "nav2_velocity_smoother",
                "node": "/velocity_smoother",
                "publishers": ["/cmd_vel"],
                "subscribers": ["/cmd_vel_nav"],
                "services": [],
                "service_clients": [],
                "action_servers": [],
                "action_clients": [],
            }
        ],
    }
    report = analyze_static_impact(
        _stage2(),
        [_finding("/tmp/nav2_params.yaml")],
        config,
        runtime_graph=runtime,
    )
    result = _result(report)
    assert result.impact_status.value == "critical_interface_reachable"
    assert any(
        edge.kind == "configuration_consumed_by_node"
        for edge in result.best_path.edges
    )


def _e5_config():
    config = _critical_config()
    config["artifact_region_map"] = {
        "mappings": [
            {
                "basename": "waffle.model",
                "owner_package": "nav2_bringup",
                "regions": [
                    {
                        "region_id": "imu.angular_velocity.z.noise.mean",
                        "consumer_package": "gazebo_plugins",
                        "consumer_node": "/turtlebot3_imu",
                    },
                    {
                        "region_id": "diff_drive",
                        "consumer_package": "gazebo_plugins",
                        "consumer_node": "/turtlebot3_diff_drive",
                    },
                ],
            }
        ]
    }
    return config


def _e5_runtime(coverage="scoped_complete"):
    return {
        "source": "week5_live_ros_graph",
        "capture": {
            "coverage": coverage,
            "missing_components": [],
            "scope": {
                "nodes": ["/turtlebot3_imu", "/turtlebot3_diff_drive"],
                "interfaces": ["/imu", "/cmd_vel"],
            },
        },
        "nodes": [
            {
                "package": "gazebo_plugins",
                "node": "/turtlebot3_imu",
                "publishers": ["/imu"],
                "subscribers": [],
                "services": [],
                "service_clients": [],
                "action_servers": [],
                "action_clients": [],
            },
            {
                "package": "gazebo_plugins",
                "node": "/turtlebot3_diff_drive",
                "publishers": ["/odom"],
                "subscribers": ["/cmd_vel"],
                "services": [],
                "service_clients": [],
                "action_servers": [],
                "action_clients": [],
            },
        ],
    }


def _e5_finding():
    path = "/tmp/waffle.model"
    return _finding(
        path,
        [{
            "file": path,
            "region_id": "imu.angular_velocity.z.noise.mean",
        }],
    )


def test_e5_imu_region_does_not_inherit_diff_drive_cmd_vel():
    result = _result(analyze_static_impact(
        _stage2(), [_e5_finding()], _e5_config(),
        runtime_graph=_e5_runtime(),
    ))
    assert result.impact_status.value == "verified_not_reachable"
    assert result.impact_score == 0.0


def test_partial_capture_cannot_verify_not_reachable():
    runtime = _e5_runtime("partial")
    result = _result(analyze_static_impact(
        _stage2(), [_e5_finding()], _e5_config(), runtime_graph=runtime,
    ))
    assert result.impact_status.value == "graph_evidence_missing"
    assert result.impact_score is None


def test_scoped_complete_without_region_binding_is_missing():
    config = _critical_config()
    result = _result(analyze_static_impact(
        _stage2(), [_e5_finding()], config, runtime_graph=_e5_runtime(),
    ))
    assert result.impact_status.value == "graph_evidence_missing"


def test_e5_owner_package_remains_nav2_bringup():
    finding = _e5_finding()
    assert finding["package_name"] == "nav2_bringup"
    config = _e5_config()
    assert config["artifact_region_map"]["mappings"][0]["owner_package"] == "nav2_bringup"
