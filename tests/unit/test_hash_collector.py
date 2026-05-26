from pathlib import Path

from ros2_sbom.collectors.hash_collector import collect_file_hashes, compute_sha256
from ros2_sbom.models.runtime_surface import RuntimeSurface


def test_compute_sha256_is_deterministic(tmp_path: Path) -> None:
    target = tmp_path / "file.txt"
    target.write_text("hello", encoding="utf-8")

    assert compute_sha256(target) == compute_sha256(target)


def test_collect_file_hashes_marks_no_baseline_matched_and_mismatched(tmp_path: Path) -> None:
    executable = tmp_path / "lib" / "demo_pkg" / "demo_node"
    plugin_library = tmp_path / "lib" / "libdemo_component.so"
    launch = tmp_path / "share" / "demo_pkg" / "launch" / "demo.launch.py"
    plugin_xml = tmp_path / "share" / "demo_pkg" / "demo_plugins.xml"
    msg_file = tmp_path / "share" / "demo_pkg" / "msg" / "Demo.msg"

    for path, content in [
        (executable, "exe"),
        (plugin_library, "plugin"),
        (launch, "launch"),
        (plugin_xml, "<library path='demo'/>"),
        (msg_file, "string data"),
    ]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    surface = RuntimeSurface(
        executables=["lib/demo_pkg/demo_node"],
        libraries=["lib/libdemo_component.so"],
        launch_files=["share/demo_pkg/launch/demo.launch.py"],
        plugin_xml_files=["share/demo_pkg/demo_plugins.xml"],
        plugin_libraries=["lib/libdemo_component.so"],
        message_interfaces=["share/demo_pkg/msg/Demo.msg"],
    )
    baseline_hashes = {
        "lib/demo_pkg/demo_node": compute_sha256(executable),
        "share/demo_pkg/launch/demo.launch.py": "not-the-real-hash",
    }

    entries = collect_file_hashes(
        install_dir=tmp_path,
        runtime_surface=surface,
        baseline_hashes=baseline_hashes,
        baseline_source="trust_on_first_use",
    )
    by_path = {entry.path: entry for entry in entries}

    assert by_path["lib/demo_pkg/demo_node"].integrity_status == "matched"
    assert by_path["share/demo_pkg/launch/demo.launch.py"].integrity_status == "mismatched"
    assert by_path["share/demo_pkg/demo_plugins.xml"].integrity_status == "no_baseline"
    assert by_path["share/demo_pkg/demo_plugins.xml"].file_type == "plugin_xml"
    assert by_path["lib/libdemo_component.so"].file_type == "plugin_library"
    assert by_path["share/demo_pkg/msg/Demo.msg"].file_type == "interface"
