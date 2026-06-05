import json

from ros2_sbom.sbom.ros2_property_mapper import ROS2PropertyMapper


def _properties_by_name(pkg: dict) -> dict[str, str]:
    properties = ROS2PropertyMapper().map_properties(pkg)
    return {prop.name: prop.value for prop in properties}


def test_maps_runtime_surface_properties_as_strings() -> None:
    values = _properties_by_name(
        {
            "runtime_surface": {
                "executables": ["controller_server"],
                "libraries": ["libcontroller_server.so"],
                "launch_files": ["controller_launch.py"],
                "plugin_xml_files": ["nav2_plugins.xml"],
                "plugin_libraries": ["libnav2_controller_plugins.so"],
                "message_interfaces": ["msg/Foo.msg"],
            },
            "depends": {"exec": [{"name": "rclcpp"}, "tf2_ros"]},
        }
    )

    assert json.loads(values["ros2:executables"]) == ["controller_server"]
    assert json.loads(values["ros2:libraries"]) == ["libcontroller_server.so"]
    assert json.loads(values["ros2:launch_files"]) == ["controller_launch.py"]
    assert json.loads(values["ros2:plugin_xml_files"]) == ["nav2_plugins.xml"]
    assert values["ros2:plugins"] == "true"
    assert json.loads(values["ros2:plugin_libraries"]) == [
        "libnav2_controller_plugins.so"
    ]
    assert values["ros2:message_interfaces"] == "true"
    assert json.loads(values["ros2:runtime_dependencies"]) == ["rclcpp", "tf2_ros"]


def test_falls_back_to_install_metadata_and_classified_deps() -> None:
    values = _properties_by_name(
        {
            "install_metadata": {
                "executables": ["map_server"],
                "libraries": ["libmap_server_core.so"],
            },
            "classified_deps": [
                {"name": "nav2_util", "kind": "ros"},
                {"name": "yaml_cpp_vendor", "kind": "ros"},
            ],
        }
    )

    assert json.loads(values["ros2:executables"]) == ["map_server"]
    assert json.loads(values["ros2:libraries"]) == ["libmap_server_core.so"]
    assert values["ros2:plugins"] == "false"
    assert values["ros2:message_interfaces"] == "false"
    assert json.loads(values["ros2:runtime_dependencies"]) == [
        "nav2_util",
        "yaml_cpp_vendor",
    ]
