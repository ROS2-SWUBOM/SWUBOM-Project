"""
tests/unit/test_static_evidence_extractor.py

StaticEvidenceExtractor 단위 테스트.
실제 ROS2 install 디렉터리에 의존하지 않고 tmp_path로 가짜 파일을 만들어 검증한다.
"""

import pytest

from ros2_sbom.analyzer.static_evidence_extractor import StaticEvidenceExtractor


@pytest.fixture
def extractor():
    return StaticEvidenceExtractor()


# ---------------------------------------------------------------------------
# keyword_match — Python 파일 스캔
# ---------------------------------------------------------------------------

class TestScanPythonFiles:
    def test_network_keyword_socket(self, extractor, tmp_path):
        py = tmp_path / "node.py"
        py.write_text("import socket\nconn = socket.connect(('host', 80))\n")
        pkg = _pkg(python_files=[str(py)])

        evidence = extractor.extract(pkg)
        kinds = [e.kind for e in evidence]
        details = [e.detail for e in evidence]

        assert "keyword_match" in kinds
        assert any("network" in d and "socket" in d for d in details)

    def test_obfuscation_base64(self, extractor, tmp_path):
        py = tmp_path / "loader.py"
        py.write_text("import base64\nexec(base64.b64decode('abc'))\n")
        pkg = _pkg(python_files=[str(py)])

        evidence = extractor.extract(pkg)
        # AST는 decode→exec 데이터 흐름을 kind="decode_exec"로 기록한다
        # (b64decode 단독은 정상 코드에도 흔해 의도적으로 미탐지)
        kinds = [e.kind for e in evidence]
        details = [e.detail for e in evidence]
        assert "decode_exec" in kinds or any("obfuscation" in d for d in details)

    def test_subprocess_keyword(self, extractor, tmp_path):
        py = tmp_path / "runner.py"
        py.write_text("import subprocess\nsubprocess.run(['ls'])\n")
        pkg = _pkg(python_files=[str(py)])

        evidence = extractor.extract(pkg)
        details = [e.detail for e in evidence if e.kind == "keyword_match"]
        assert any("subprocess" in d for d in details)

    def test_no_keyword_no_evidence(self, extractor, tmp_path):
        py = tmp_path / "clean.py"
        py.write_text("def add(a, b):\n    return a + b\n")
        pkg = _pkg(python_files=[str(py)])

        evidence = extractor.extract(pkg)
        keyword_evidence = [e for e in evidence if e.kind == "keyword_match"]
        assert keyword_evidence == []

    def test_missing_file_skipped(self, extractor, tmp_path):
        pkg = _pkg(python_files=[str(tmp_path / "nonexistent.py")])
        evidence = extractor.extract(pkg)
        assert evidence == []

    def test_source_includes_line_number(self, extractor, tmp_path):
        py = tmp_path / "node.py"
        py.write_text("import socket\nsocket.socket()\n")
        pkg = _pkg(python_files=[str(py)])

        evidence = extractor.extract(pkg)
        sources = [e.source for e in evidence if e.kind == "keyword_match"]
        assert any(":2" in s for s in sources)

    def test_relative_python_file_resolves_from_install_path(self, extractor, tmp_path):
        py = tmp_path / "lib" / "test_package" / "node.py"
        py.parent.mkdir(parents=True)
        py.write_text("import socket\nsocket.socket()\n")
        pkg = _pkg(python_files=["lib/test_package/node.py"])
        pkg["install_metadata"] = {"install_path": str(tmp_path)}

        evidence = extractor.extract(pkg)
        details = [e.detail for e in evidence if e.kind == "keyword_match"]

        assert any("network" in detail for detail in details)


# ---------------------------------------------------------------------------
# launch_pattern — Launch 파일 스캔
# ---------------------------------------------------------------------------

class TestScanLaunchFiles:
    def test_execute_process_detected(self, extractor, tmp_path):
        launch = tmp_path / "test.launch.py"
        launch.write_text(
            "from launch.actions import ExecuteProcess\n"
            "action = ExecuteProcess(cmd=['ls'], output='screen')\n"
        )
        pkg = _pkg(launch_files=[str(launch)])

        evidence = extractor.extract(pkg)
        kinds = [e.kind for e in evidence]
        assert "launch_pattern" in kinds

    def test_clean_launch_no_evidence(self, extractor, tmp_path):
        launch = tmp_path / "clean.launch.py"
        launch.write_text(
            "from launch import LaunchDescription\n"
            "from launch_ros.actions import Node\n"
            "def generate_launch_description():\n"
            "    return LaunchDescription([])\n"
        )
        pkg = _pkg(launch_files=[str(launch)])

        evidence = extractor.extract(pkg)
        launch_evidence = [e for e in evidence if e.kind == "launch_pattern"]
        assert launch_evidence == []

    def test_missing_launch_file_skipped(self, extractor, tmp_path):
        pkg = _pkg(launch_files=[str(tmp_path / "missing.launch.py")])
        evidence = extractor.extract(pkg)
        assert evidence == []


# ---------------------------------------------------------------------------
# native_extension — .so in python_files
# ---------------------------------------------------------------------------

class TestNativeExtensions:
    def test_so_in_python_files_detected(self, extractor, tmp_path):
        so = tmp_path / "my_ext.cpython-310-x86_64-linux-gnu.so"
        so.write_bytes(b"\x7fELF")  # 파일이 존재해야 함
        pkg = _pkg(python_files=[str(so)])

        evidence = extractor.extract(pkg)
        kinds = [e.kind for e in evidence]
        assert "native_extension" in kinds

    def test_pure_python_no_native_evidence(self, extractor, tmp_path):
        py = tmp_path / "module.py"
        py.write_text("x = 1\n")
        pkg = _pkg(python_files=[str(py)])

        evidence = extractor.extract(pkg)
        native = [e for e in evidence if e.kind == "native_extension"]
        assert native == []


# ---------------------------------------------------------------------------
# path_mismatch — Plugin XML vs runtime libraries
# ---------------------------------------------------------------------------

class TestPluginXmlPaths:
    def test_mismatch_detected(self, extractor, tmp_path):
        # XML 경로에 패키지 이름(test_package)이 포함돼야 필터를 통과함
        own_dir = tmp_path / "test_package"
        own_dir.mkdir()
        xml = own_dir / "plugins.xml"
        xml.write_text(
            '<library path="my_special_plugin">'
            '<class type="Foo" base_class_type="Bar"/>'
            '</library>'
        )
        pkg = _pkg(
            plugin_xml_files=[str(xml)],
            libraries=[str(tmp_path / "libother_plugin.so")],
        )

        evidence = extractor.extract(pkg)
        kinds = [e.kind for e in evidence]
        assert "path_mismatch" in kinds

    def test_matching_library_no_mismatch(self, extractor, tmp_path):
        own_dir = tmp_path / "test_package"
        own_dir.mkdir()
        xml = own_dir / "plugins.xml"
        xml.write_text('<library path="my_plugin"><class type="X" base_class_type="Y"/></library>')
        pkg = _pkg(
            plugin_xml_files=[str(xml)],
            libraries=[str(tmp_path / "libmy_plugin.so")],
        )

        evidence = extractor.extract(pkg)
        mismatch = [e for e in evidence if e.kind == "path_mismatch"]
        assert mismatch == []

    def test_missing_xml_skipped(self, extractor, tmp_path):
        pkg = _pkg(plugin_xml_files=[str(tmp_path / "nonexistent.xml")])
        evidence = extractor.extract(pkg)
        assert evidence == []

    def test_malformed_xml_skipped(self, extractor, tmp_path):
        xml = tmp_path / "bad.xml"
        xml.write_text("<not valid xml<<<")
        pkg = _pkg(plugin_xml_files=[str(xml)])
        evidence = extractor.extract(pkg)
        mismatch = [e for e in evidence if e.kind == "path_mismatch"]
        assert mismatch == []

    def test_foreign_package_xml_ignored(self, extractor, tmp_path):
        # stage2가 다른 패키지의 XML을 섞어넣어도 자기 패키지 이름이 없으면 무시
        foreign_xml = tmp_path / "other_package" / "plugins.xml"
        foreign_xml.parent.mkdir()
        foreign_xml.write_text(
            '<library path="foreign_lib"><class type="X" base_class_type="Y"/></library>'
        )
        pkg = _pkg(plugin_xml_files=[str(foreign_xml)], libraries=[])
        evidence = extractor.extract(pkg)
        mismatch = [e for e in evidence if e.kind == "path_mismatch"]
        assert mismatch == []

    def test_own_xml_mismatch_still_detected(self, extractor, tmp_path):
        # 자기 패키지 XML의 mismatch는 여전히 탐지돼야 함
        own_dir = tmp_path / "test_package"
        own_dir.mkdir()
        own_xml = own_dir / "plugins.xml"
        own_xml.write_text(
            '<library path="missing_lib"><class type="X" base_class_type="Y"/></library>'
        )
        pkg = _pkg(plugin_xml_files=[str(own_xml)], libraries=[])
        evidence = extractor.extract(pkg)
        mismatch = [e for e in evidence if e.kind == "path_mismatch"]
        assert len(mismatch) == 1


# ---------------------------------------------------------------------------
# 헬퍼
# ---------------------------------------------------------------------------

def _pkg(
    python_files: list[str] | None = None,
    launch_files: list[str] | None = None,
    plugin_xml_files: list[str] | None = None,
    libraries: list[str] | None = None,
) -> dict:
    return {
        "name": "test_package",
        "runtime_surface": {
            "python_files":   python_files or [],
            "launch_files":   launch_files or [],
            "plugin_xml_files": plugin_xml_files or [],
            "libraries":      libraries or [],
            "plugin_libraries": [],
            "executables":    [],
        },
        "security_status": {},
    }
