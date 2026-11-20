from ros2_sbom.impact.static import analyze_static_impact
from ros2_sbom.impact.vd_graph import VDGraph
from ros2_sbom.models.impact import ImpactReport, ImpactStatus


CRITICAL_CONFIG = {
    "remapping": {"match_base_name": True},
    "interfaces": [
        {"name": "/cmd_vel", "kind": "topic", "criticality": "critical", "weight": 1.0},
        {"name": "/navigate_to_pose", "kind": "action", "criticality": "medium", "weight": 0.4},
    ]
}


def test_top_k_path_uses_report_id_and_explicit_topic():
    graph = VDGraph(CRITICAL_CONFIG)
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "drive_pkg",
                    "runtime_surface": {
                        "executables": ["drive_node"],
                        "published_topics": ["/cmd_vel"],
                    },
                }
            ]
        }
    )
    graph.add_findings(
        [
            {
                "report_id": "stable-1",
                "finding_id": "same_type",
                "package_name": "drive_pkg",
                "severity": "high",
            }
        ]
    )

    paths = graph.top_k_paths("finding:stable-1")

    assert paths[0].target_interface == "/cmd_vel"
    assert paths[0].distance == 4
    assert paths[0].path_confidence > 0
    assert paths[0].edges[0].src == "finding:stable-1"


def test_static_impact_returns_contract_report_and_score_factors():
    stage2 = {
        "packages": [
            {
                "name": "nav2_controller",
                "runtime_surface": {"executables": ["controller_server"]},
                "depends": {"exec": [{"name": "geometry_msgs"}]},
            }
        ]
    }
    findings = [
        {
            "report_id": "r1",
            "finding_id": "runtime_surface_changed",
            "package_name": "nav2_controller",
            "severity": "medium",
            "confidence": 0.8,
        }
    ]

    report = analyze_static_impact(stage2, findings, CRITICAL_CONFIG)

    assert isinstance(report, ImpactReport)
    result = report.packages["nav2_controller"][0]
    assert result.impact_status == ImpactStatus.CRITICAL_INTERFACE_REACHABLE
    assert result.impact_score is not None
    assert result.impact_score > 0
    assert result.factor.distance is not None
    assert result.best_path is not None


def test_no_interface_evidence_is_unknown_not_zero():
    stage2 = {"packages": [{"name": "utility_pkg", "runtime_surface": {"executables": ["helper"]}}]}
    findings = [
        {
            "report_id": "r2",
            "finding_id": "suspicious_file",
            "package_name": "utility_pkg",
            "severity": "high",
        }
    ]

    report = analyze_static_impact(stage2, findings, CRITICAL_CONFIG)
    result = report.packages["utility_pkg"][0]

    assert result.impact_status == ImpactStatus.GRAPH_EVIDENCE_MISSING
    assert result.impact_score is None


def test_unreachable_with_other_interface_evidence_is_verified_zero():
    stage2 = {
        "packages": [
            {
                "name": "drive_pkg",
                "runtime_surface": {"executables": ["drive_node"], "published_topics": ["/cmd_vel"]},
            },
            {"name": "utility_pkg", "runtime_surface": {"executables": ["helper"]}},
        ]
    }
    findings = [
        {
            "report_id": "r3",
            "finding_id": "utility_issue",
            "package_name": "utility_pkg",
            "severity": "high",
        }
    ]

    report = analyze_static_impact(stage2, findings, CRITICAL_CONFIG)
    result = report.packages["utility_pkg"][0]

    assert result.impact_status == ImpactStatus.VERIFIED_NOT_REACHABLE
    assert result.impact_score == 0.0


def test_action_interface_from_runtime_graph():
    stage2 = {"packages": [{"name": "nav_client", "runtime_surface": {"executables": ["client"]}}]}
    runtime_graph = {
        "nodes": [
            {
                "package": "nav_client",
                "node": "/client",
                "action_clients": ["/navigate_to_pose"],
            }
        ]
    }
    findings = [
        {
            "report_id": "r4",
            "finding_id": "action_issue",
            "package_name": "nav_client",
            "severity": "medium",
        }
    ]

    report = analyze_static_impact(stage2, findings, CRITICAL_CONFIG, runtime_graph=runtime_graph)
    result = report.packages["nav_client"][0]

    assert result.impact_status == ImpactStatus.CRITICAL_INTERFACE_REACHABLE
    assert result.best_path.interface_kind == "action"


def test_runtime_remapped_topic_matches_critical_base_name():
    stage2 = {"packages": [{"name": "drive_pkg", "runtime_surface": {"executables": ["driver"]}}]}
    runtime_graph = {
        "nodes": [
            {
                "package": "drive_pkg",
                "node": "/driver",
                "publishers": ["/robot1/cmd_vel"],
            }
        ]
    }
    findings = [
        {
            "report_id": "r5",
            "finding_id": "drive_issue",
            "package_name": "drive_pkg",
            "severity": "high",
            "confidence": 1.0,
        }
    ]

    report = analyze_static_impact(stage2, findings, CRITICAL_CONFIG, runtime_graph=runtime_graph)
    result = report.packages["drive_pkg"][0]

    assert result.impact_status == ImpactStatus.CRITICAL_INTERFACE_REACHABLE
    assert result.best_path.target_interface == "/cmd_vel"
    assert any(edge.kind == "topic_remapped_to" for edge in result.best_path.edges)


def test_keyword_interface_path_is_marked_inferred_only():
    graph = VDGraph(CRITICAL_CONFIG)
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "nav2_controller",
                    "runtime_surface": {"executables": ["controller_server"]},
                }
            ]
        }
    )
    graph.add_findings(
        [
            {
                "report_id": "r6",
                "finding_id": "keyword_issue",
                "package_name": "nav2_controller",
                "severity": "medium",
                "confidence": 1.0,
            }
        ]
    )

    paths = graph.top_k_paths("finding:r6")

    assert paths[0].target_interface == "/cmd_vel"
    assert paths[0].inferred_only is True


def test_static_cpp_graph_uses_source_call_confidence():
    graph = VDGraph(CRITICAL_CONFIG)
    graph.add_runtime_graph(
        {
            "source": "static_cpp_source_call",
            "nodes": [
                {"package": "drive_pkg", "node": "/driver", "publishers": ["/cmd_vel"]}
            ],
        }
    )

    edges = [edge for edge in graph.edges if edge.dst == "topic:/cmd_vel"]
    assert edges
    assert all(edge.inference_method.value == "source_call" for edge in edges)
    assert all(edge.confidence == 0.9 for edge in edges)



def test_configured_plugin_composition_routes_interface_through_host_node():
    config = {
        **CRITICAL_CONFIG,
        "plugin_composition": {
            "mappings": [
                {
                    "plugin_package": "drive_plugin",
                    "plugin_alias": "FollowPath",
                    "plugin_class": "drive_plugin::Controller",
                    "host_package": "nav2_controller",
                    "host_node": "controller_server",
                }
            ]
        },
    }
    graph = VDGraph(config)
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "drive_plugin",
                    "runtime_surface": {
                        "cpp_interfaces": [
                            {
                                "kind": "topic",
                                "direction": "publish",
                                "topic": "/cmd_vel",
                                "tier": "literal",
                            }
                        ]
                    },
                },
                {
                    "name": "nav2_controller",
                    "runtime_surface": {
                        "executables": ["controller_server"]
                    },
                },
            ]
        }
    )

    plugin_id = "plugin:drive_plugin:drive_plugin::Controller"
    host_id = "node:nav2_controller:controller_server"
    topic_id = "topic:/cmd_vel"

    assert any(
        edge.src == plugin_id
        and edge.dst == host_id
        and edge.kind == "plugin_loaded_by_node"
        for edge in graph.edges
    )
    assert any(
        edge.src == host_id
        and edge.dst == topic_id
        and edge.kind == "node_publishes_topic"
        and edge.inference_method.value == "source_call"
        for edge in graph.edges
    )
    assert not any(
        edge.src == plugin_id and edge.dst == topic_id
        for edge in graph.edges
    )


def test_approved_node_package_map_attributes_interface_to_unique_node():
    config = {
        **CRITICAL_CONFIG,
        "node_package_map": {
            "/waypoint_follower": "nav2_waypoint_follower"
        },
    }
    graph = VDGraph(config)
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "nav2_waypoint_follower",
                    "runtime_surface": {
                        "cpp_interfaces": [
                            {
                                "kind": "action",
                                "direction": "call",
                                "topic": "/navigate_to_pose",
                                "tier": "literal",
                            }
                        ]
                    },
                }
            ]
        }
    )

    node_id = "node:nav2_waypoint_follower:waypoint_follower"
    assert any(
        edge.src == "pkg:nav2_waypoint_follower"
        and edge.dst == node_id
        and edge.kind == "package_runs_node"
        and edge.evidence_source == "node_package_map_config"
        for edge in graph.edges
    )
    assert any(
        edge.src == node_id
        and edge.dst == "action:/navigate_to_pose"
        and edge.kind == "node_calls_action"
        for edge in graph.edges
    )
    assert not any(
        edge.src == "pkg:nav2_waypoint_follower"
        and edge.dst == "action:/navigate_to_pose"
        for edge in graph.edges
    )


def test_approved_node_package_map_does_not_guess_between_multiple_nodes():
    config = {
        **CRITICAL_CONFIG,
        "node_package_map": {
            "/first": "multi_node_pkg",
            "/second": "multi_node_pkg",
        },
    }
    graph = VDGraph(config)
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "multi_node_pkg",
                    "runtime_surface": {
                        "cpp_interfaces": [
                            {
                                "kind": "topic",
                                "direction": "publish",
                                "topic": "/cmd_vel",
                                "tier": "literal",
                            }
                        ]
                    },
                }
            ]
        }
    )

    assert any(
        edge.src == "pkg:multi_node_pkg"
        and edge.dst == "topic:/cmd_vel"
        for edge in graph.edges
    )
    assert not any(
        edge.src.startswith("node:multi_node_pkg:")
        and edge.dst == "topic:/cmd_vel"
        for edge in graph.edges
    )


def test_static_critical_filter_uses_node_specific_effective_remappings():
    config = {
        **CRITICAL_CONFIG,
        "interfaces": [
            *CRITICAL_CONFIG["interfaces"],
            {
                "name": "/cmd_vel_nav",
                "kind": "topic",
                "criticality": "critical",
                "weight": 1.0,
            },
        ],
        "node_package_map": {
            "/velocity_smoother": "nav2_velocity_smoother"
        },
        "effective_remappings": {
            "entries": [
                {
                    "node": "/velocity_smoother",
                    "direction": "subscribe",
                    "declared": "/cmd_vel",
                    "effective": "/cmd_vel_nav",
                },
                {
                    "node": "/velocity_smoother",
                    "direction": "publish",
                    "declared": "/cmd_vel_smoothed",
                    "effective": "/cmd_vel",
                },
            ]
        },
    }
    graph = VDGraph(config)
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "nav2_velocity_smoother",
                    "runtime_surface": {
                        "cpp_interfaces": [
                            {
                                "kind": "topic",
                                "direction": "subscribe",
                                "topic": "/cmd_vel",
                                "tier": "literal",
                            },
                            {
                                "kind": "topic",
                                "direction": "publish",
                                "topic": "/cmd_vel_smoothed",
                                "tier": "literal",
                            },
                        ]
                    },
                }
            ]
        }
    )
    graph.add_findings(
        [
            {
                "report_id": "velocity-smoother",
                "finding_id": "test",
                "package_name": "nav2_velocity_smoother",
                "severity": "medium",
            }
        ]
    )

    node_id = "node:nav2_velocity_smoother:velocity_smoother"
    remap_edges = [
        edge
        for edge in graph.edges
        if edge.evidence_source == "effective_remappings_config"
    ]
    assert {edge.dst for edge in remap_edges} == {
        "topic:/cmd_vel",
        "topic:/cmd_vel_nav",
    }
    assert any(
        edge.src == node_id
        and edge.kind == "node_publishes_topic"
        and edge.dst.startswith("observed:topic:")
        for edge in graph.edges
    )
    assert not any(
        edge.src == node_id and edge.dst == "topic:/cmd_vel"
        for edge in graph.edges
    )

    paths = graph.top_k_paths("finding:velocity-smoother")
    assert paths
    assert paths[0].target_interface == "/cmd_vel"
    assert any(
        edge.kind == "topic_remapped_to"
        for edge in paths[0].edges
    )


def test_declared_critical_name_is_not_terminal_before_remapping():
    config = {
        **CRITICAL_CONFIG,
        "interfaces": [
            *CRITICAL_CONFIG["interfaces"],
            {
                "name": "/cmd_vel_nav",
                "kind": "topic",
                "criticality": "critical",
                "weight": 1.0,
            },
        ],
        "node_package_map": {
            "/controller_server": "nav2_controller"
        },
        "effective_remappings": {
            "entries": [
                {
                    "node": "/controller_server",
                    "direction": "publish",
                    "declared": "/cmd_vel",
                    "effective": "/cmd_vel_nav",
                }
            ]
        },
    }
    graph = VDGraph(config)
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "nav2_controller",
                    "runtime_surface": {
                        "cpp_interfaces": [
                            {
                                "kind": "topic",
                                "direction": "publish",
                                "topic": "/cmd_vel",
                                "tier": "literal",
                            }
                        ]
                    },
                }
            ]
        }
    )
    graph.add_findings(
        [
            {
                "report_id": "controller",
                "finding_id": "test",
                "package_name": "nav2_controller",
                "severity": "medium",
            }
        ]
    )

    paths = graph.top_k_paths("finding:controller")
    assert paths
    assert paths[0].target_interface == "/cmd_vel_nav"
    assert all(path.target_interface != "/cmd_vel" for path in paths)


def test_type_only_requires_approved_mapping_and_param_default_is_not_an_edge():
    config = {
        **CRITICAL_CONFIG,
        "type_to_interface_mapping": {
            "geometry_msgs::msg::Twist": [
                {"name": "/cmd_vel", "kind": "topic", "direction": "publish"}
            ]
        },
    }
    graph = VDGraph(config)
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "param_pkg",
                    "runtime_surface": {
                        "type_only_interfaces": [
                            {
                                "kind": "topic",
                                "direction": "publish",
                                "topic": None,
                                "message_type": "geometry_msgs::msg::Twist",
                                "tier": "type_only",
                            }
                        ],
                        "param_default_topics": ["/speed_limit"],
                    },
                }
            ]
        }
    )

    edges = [edge for edge in graph.edges if edge.dst == "topic:/cmd_vel"]
    assert edges
    assert all(edge.inference_method.value == "type_inferred" for edge in edges)
    assert all(edge.confidence == 0.5 for edge in edges)
    assert graph.coverage_counts()["unresolved_param_default_topics"] == 1


def test_partial_runtime_absence_is_inconclusive():
    stage2 = {"packages": [{"name": "utility_pkg", "runtime_surface": {"executables": ["helper"]}}]}
    findings = [{"report_id": "r7", "finding_id": "utility_issue", "package_name": "utility_pkg", "severity": "high"}]
    runtime_graph = {
        "capture": {"coverage": "partial", "launch_profile": "navigation_launch"},
        "nodes": [{"package": "other_pkg", "node": "/driver", "publishers": ["/cmd_vel"]}],
    }

    report = analyze_static_impact(stage2, findings, CRITICAL_CONFIG, runtime_graph=runtime_graph)

    assert report.packages["utility_pkg"][0].impact_status == ImpactStatus.GRAPH_EVIDENCE_MISSING
    assert "runtime graph capture is partial" in report.analysis_limitations[0]


def test_shared_dependency_does_not_create_sibling_propagation_path():
    graph = VDGraph(CRITICAL_CONFIG)
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "source_pkg",
                    "runtime_surface": {"executables": ["source_node"]},
                    "depends": {"exec": [{"name": "geometry_msgs"}]},
                },
                {
                    "name": "drive_pkg",
                    "runtime_surface": {
                        "executables": ["drive_node"],
                        "published_topics": ["/cmd_vel"],
                    },
                    "depends": {"exec": [{"name": "geometry_msgs"}]},
                },
            ]
        }
    )
    graph.add_findings(
        [
            {
                "report_id": "d8-sibling",
                "finding_id": "suspicious_network_behavior",
                "package_name": "source_pkg",
                "severity": "high",
            }
        ]
    )

    assert graph.top_k_paths("finding:d8-sibling") == []


def test_subscriber_does_not_propagate_to_critical_topic():
    graph = VDGraph(CRITICAL_CONFIG)
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "logger_pkg",
                    "runtime_surface": {"executables": ["logger_node"]},
                }
            ]
        }
    )
    graph.add_runtime_graph(
        {
            "source": "runtime_ros_graph",
            "nodes": [
                {
                    "package": "logger_pkg",
                    "node": "/logger_node",
                    "subscribers": ["/cmd_vel"],
                }
            ],
        }
    )
    graph.add_findings(
        [
            {
                "report_id": "d2-subscriber",
                "finding_id": "logger_issue",
                "package_name": "logger_pkg",
                "severity": "high",
            }
        ]
    )

    assert graph.top_k_paths("finding:d2-subscriber") == []


def test_configured_actuator_subscriber_is_reachable_as_node_terminal():
    config = {
        **CRITICAL_CONFIG,
        "actuator_nodes": ["/picar_b_bridge"],
    }
    graph = VDGraph(config)
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "picar_b_bridge",
                    "runtime_surface": {"executables": ["bridge"]},
                }
            ]
        }
    )
    graph.add_runtime_graph(
        {
            "source": "runtime_ros_graph",
            "nodes": [
                {
                    "package": "picar_b_bridge",
                    "node": "/picar_b_bridge",
                    "subscribers": ["/cmd_vel", "/picar/estop"],
                    "publishers": ["/picar/status"],
                }
            ],
        }
    )
    graph.add_findings(
        [
            {
                "report_id": "picar-actuator",
                "finding_id": "hash_mismatch",
                "package_name": "picar_b_bridge",
                "severity": "high",
            }
        ]
    )

    paths = graph.top_k_paths("finding:picar-actuator")

    assert paths
    assert paths[0].target_interface == "/picar_b_bridge"
    assert paths[0].interface_kind == "actuator"
    assert all(
        edge.kind != "node_subscribes_topic"
        for edge in paths[0].edges
    )


def test_publisher_propagates_through_topic_to_actuator_subscriber():
    config = {
        **CRITICAL_CONFIG,
        "actuator_nodes": ["/hardware_sink"],
    }
    graph = VDGraph(config)
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "source_pkg",
                    "runtime_surface": {"executables": ["source_node"]},
                },
                {
                    "name": "sink_pkg",
                    "runtime_surface": {"executables": ["sink_node"]},
                },
            ]
        }
    )
    graph.add_runtime_graph(
        {
            "source": "runtime_ros_graph",
            "nodes": [
                {
                    "package": "source_pkg",
                    "node": "/source_node",
                    "publishers": ["/relay_signal"],
                },
                {
                    "package": "sink_pkg",
                    "node": "/hardware_sink",
                    "subscribers": ["/relay_signal"],
                },
            ],
        }
    )
    graph.add_findings(
        [
            {
                "report_id": "d2-publisher-flow",
                "finding_id": "source_issue",
                "package_name": "source_pkg",
                "severity": "high",
            }
        ]
    )

    paths = graph.top_k_paths("finding:d2-publisher-flow")

    assert paths
    assert paths[0].target_interface == "/hardware_sink"
    assert paths[0].interface_kind == "actuator"
    assert any(
        edge.kind == "topic_subscribed_by_node"
        for edge in paths[0].edges
    )


def test_picar_three_finding_acceptance_fixture():
    config = {
        **CRITICAL_CONFIG,
        "actuator_nodes": ["/picar_b_bridge"],
    }
    graph = VDGraph(config)
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "nav2_amc1",
                    "runtime_surface": {"executables": ["localizer"]},
                    "depends": {"exec": [{"name": "geometry_msgs"}]},
                },
                {
                    "name": "picar_b_bridge",
                    "runtime_surface": {"executables": ["bridge"]},
                    "depends": {"exec": [{"name": "geometry_msgs"}]},
                },
            ]
        }
    )
    graph.add_runtime_graph(
        {
            "source": "runtime_ros_graph",
            "nodes": [
                {
                    "package": "picar_b_bridge",
                    "node": "/picar_b_bridge",
                    "subscribers": ["/cmd_vel", "/picar/estop"],
                    "publishers": ["/picar/status"],
                }
            ],
        }
    )
    graph.add_findings(
        [
            {
                "report_id": "nav2_amc1:suspicious_network_behavior",
                "finding_id": "suspicious_network_behavior",
                "package_name": "nav2_amc1",
                "severity": "high",
            },
            {
                "report_id": "picar_b_bridge:hash_mismatch",
                "finding_id": "hash_mismatch",
                "package_name": "picar_b_bridge",
                "severity": "high",
            },
            {
                "report_id": "picar_b_bridge:modified_known_package",
                "finding_id": "modified_known_package",
                "package_name": "picar_b_bridge",
                "severity": "critical",
            },
        ]
    )

    nav2_paths = graph.top_k_paths(
        "finding:nav2_amc1:suspicious_network_behavior"
    )
    hash_paths = graph.top_k_paths(
        "finding:picar_b_bridge:hash_mismatch"
    )
    modified_paths = graph.top_k_paths(
        "finding:picar_b_bridge:modified_known_package"
    )

    assert nav2_paths == []

    for paths in (hash_paths, modified_paths):
        assert paths
        assert paths[0].target_interface == "/picar_b_bridge"
        assert paths[0].interface_kind == "actuator"
        assert all(
            edge.kind != "node_subscribes_topic"
            for edge in paths[0].edges
        )



def test_d11_keyword_uses_only_node_bearing_artifacts():
    graph = VDGraph(CRITICAL_CONFIG)
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "navigation2",
                    "depends": {"exec": [{"name": "nav2_controller"}]},
                },
                {"name": "nav2_dwb_controller"},
                {
                    "name": "nav2_behavior_tree",
                    "runtime_surface": {
                        "libraries": [
                            "lib/libnav2_assisted_teleop_action_bt_node.so"
                        ]
                    },
                },
                {
                    "name": "nav2_system_tests",
                    "runtime_surface": {
                        "published_topics": ["/cmd_vel"],
                        "cpp_interfaces": [
                            {
                                "kind": "topic",
                                "direction": "publish",
                                "topic": "/cmd_vel",
                                "tier": "literal",
                            }
                        ],
                    },
                },
                {
                    "name": "real_controller",
                    "runtime_surface": {
                        "executables": ["controller_server"]
                    },
                },
            ]
        }
    )

    cmd_vel_sources = {
        edge.src
        for edge in graph.edges
        if edge.dst == "topic:/cmd_vel"
        and edge.kind == "node_publishes_topic"
    }

    assert cmd_vel_sources == {
        "node:real_controller:controller_server"
    }


# --- Week 7: shared dependency attribution (Trivy PyYAML CVE-2020-14343 case) ---

PYYAML = {"name": "pyyaml", "purl": "pkg:pypi/pyyaml@5.3.1"}


def _shared_pyyaml_stage2():
    return {
        "packages": [
            {
                "name": "reachable_pkg",
                "runtime_surface": {"executables": ["drive_node"], "published_topics": ["/cmd_vel"]},
                "depends": {"exec": [dict(PYYAML)]},
            },
            {
                "name": "isolated_pkg",
                "runtime_surface": {"executables": ["helper_node"]},
                "depends": {"exec": [dict(PYYAML)]},
            },
        ]
    }


def _cve_finding(report_id, package_name):
    return {
        "report_id": report_id,
        "finding_id": "known_vulnerability",
        "package_name": package_name,
        "severity": "critical",
        "affected_components": [{"type": "pip_dependency", **PYYAML}],
    }


def test_dependency_finding_does_not_borrow_sibling_control_path():
    graph = VDGraph(CRITICAL_CONFIG)
    graph.build_from_stage2(_shared_pyyaml_stage2())
    graph.add_findings([_cve_finding("iso", "isolated_pkg"), _cve_finding("reach", "reachable_pkg")])

    assert graph.top_k_paths("finding:iso") == []
    reach = graph.top_k_paths("finding:reach")
    assert reach and reach[0].target_interface == "/cmd_vel"
    assert "pkg:reachable_pkg" in reach[0].nodes


def test_dependency_finding_keeps_shared_purl_identifier():
    graph = VDGraph(CRITICAL_CONFIG)
    graph.build_from_stage2(_shared_pyyaml_stage2())
    graph.add_findings([_cve_finding("iso", "isolated_pkg")])

    dep_nodes = [n for n in graph.nodes if n.startswith("dep:")]
    assert dep_nodes == ["dep:pkg:pypi/pyyaml@5.3.1"]


def test_unscoped_dependency_traversal_reproduces_cross_propagation():
    config = dict(CRITICAL_CONFIG, finding_scoped_dependencies=False)
    graph = VDGraph(config)
    graph.build_from_stage2(_shared_pyyaml_stage2())
    graph.add_findings([_cve_finding("iso", "isolated_pkg")])

    paths = graph.top_k_paths("finding:iso")
    assert paths and "pkg:reachable_pkg" in paths[0].nodes
