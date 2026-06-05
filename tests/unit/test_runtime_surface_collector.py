import stat
from pathlib import Path

from ros2_sbom.collectors.runtime_surface_collector import (
    collect_runtime_surface,
    compare_with_baseline_surface,
)
from ros2_sbom.models.runtime_surface import RuntimeSurface


def test_collect_runtime_surface_finds_ros2_runtime_files(tmp_path: Path) -> None:
    pkg_root = tmp_path / "install" / "demo_pkg"
    executable = pkg_root / "lib" / "demo_pkg" / "demo_node"
    library = pkg_root / "lib" / "libdemo_component.so"
    launch = pkg_root / "share" / "demo_pkg" / "launch" / "demo.launch.py"
    plugin_xml = pkg_root / "share" / "demo_pkg" / "demo_plugins.xml"
    python_file = pkg_root / "lib" / "python3.10" / "site-packages" / "demo_pkg" / "node.py"
    msg_file = pkg_root / "share" / "demo_pkg" / "msg" / "Demo.msg"

    for path in [executable, library, launch, plugin_xml, python_file, msg_file]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("content", encoding="utf-8")

    plugin_xml.write_text(
        '<class_libraries><library path="demo_component"/></class_libraries>',
        encoding="utf-8",
    )
    executable.chmod(executable.stat().st_mode | stat.S_IXUSR)

    surface = collect_runtime_surface(tmp_path / "install", "demo_pkg")

    assert surface.executables == ["lib/demo_pkg/demo_node"]
    assert surface.libraries == ["lib/libdemo_component.so"]
    assert surface.launch_files == ["share/demo_pkg/launch/demo.launch.py"]
    assert surface.plugin_xml_files == ["share/demo_pkg/demo_plugins.xml"]
    assert surface.plugin_libraries == ["lib/libdemo_component.so"]
    assert surface.python_files == ["lib/python3.10/site-packages/demo_pkg/node.py"]
    assert surface.message_interfaces == ["share/demo_pkg/msg/Demo.msg"]


def test_compare_with_baseline_surface_reports_added_and_removed_files() -> None:
    current = RuntimeSurface(
        executables=["lib/demo_pkg/new_node"],
        libraries=["lib/libdemo_component.so"],
        plugin_libraries=["lib/libdemo_component.so"],
    )
    baseline = RuntimeSurface(
        executables=["lib/demo_pkg/old_node"],
        libraries=["lib/libdemo_component.so"],
        plugin_libraries=["lib/libold_plugin.so"],
    )

    diff = compare_with_baseline_surface(current, baseline)

    assert diff.has_changes()
    assert diff.added["executables"] == ["lib/demo_pkg/new_node"]
    assert diff.removed["executables"] == ["lib/demo_pkg/old_node"]
    assert diff.added["plugin_libraries"] == ["lib/libdemo_component.so"]
    assert diff.removed["plugin_libraries"] == ["lib/libold_plugin.so"]
    assert diff.added["libraries"] == []
    assert diff.removed["libraries"] == []
