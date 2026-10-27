import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_config(name: str) -> dict:
    return json.loads(
        (PROJECT_ROOT / "config" / name).read_text(encoding="utf-8")
    )


def test_rviz_candidate_is_not_an_approved_runtime_mapping():
    mapping = _load_config("nav2_node_package_map.json")
    scope = _load_config("nav2_reconciliation_scope.json")

    assert len(mapping) == 21
    assert "nav2_rviz_plugins" not in mapping.values()

    [rviz] = scope["out_of_scenario_scope"]
    assert rviz["package"] == "nav2_rviz_plugins"
    assert rviz["interface"] == "/navigate_to_pose"
    assert rviz["approved_node_mapping"] is None
    assert rviz["source_based_candidate"] == {
        "status": "not_runtime_verified",
        "host_process": "rviz2",
        "host_package": "rviz2",
        "launch_file": "nav2_bringup/launch/rviz_launch.py",
        "action_client_node": "navigation_dialog_action_client",
        "source_file": "nav2_rviz_plugins/src/nav2_panel.cpp",
    }


def test_velocity_smoother_effective_remappings_are_node_specific():
    config = _load_config("nav2_effective_remappings.json")
    entries = {
        (entry["node"], entry["direction"], entry["declared"]): entry["effective"]
        for entry in config["entries"]
    }

    assert entries == {
        ("/controller_server", "publish", "/cmd_vel"): "/cmd_vel_nav",
        ("/velocity_smoother", "subscribe", "/cmd_vel"): "/cmd_vel_nav",
        ("/velocity_smoother", "publish", "/cmd_vel_smoothed"): "/cmd_vel",
    }
