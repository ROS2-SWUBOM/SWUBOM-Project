from types import SimpleNamespace

from ros2_sbom.collectors.package_url import (
    attach_resolved_metadata,
    build_purl,
    enrich_dependency_purls,
    infer_ecosystem,
)
from ros2_sbom.resolver.purl import enrich_stage2_purls, make_purl


def test_builds_osv_ready_pypi_purl():
    assert build_purl("PyYAML", "5.3.1", "pypi") == "pkg:pypi/pyyaml@5.3.1"


def test_builds_ros_apt_package_as_deb_purl():
    assert (
        build_purl("ros-humble-nav2-amcl", "1.1.20", "ros")
        == "pkg:deb/ros-humble-nav2-amcl@1.1.20"
    )


def test_infers_apt_ecosystem_from_baseline():
    baseline = SimpleNamespace(
        package_name="ros-humble-nav2-amcl",
        baseline_source="package_manager",
        baseline_trust="high",
        baseline_available=True,
        provenance_status="official",
        version="1.1.20",
        metadata={"package_manager": "apt"},
    )

    assert infer_ecosystem(SimpleNamespace(name="ros-humble-nav2-amcl"), baseline) == "apt"


def test_attaches_resolved_metadata_to_object_package():
    baseline = SimpleNamespace(
        package_name="ros-humble-nav2-amcl",
        baseline_source="package_manager",
        baseline_trust="high",
        baseline_available=True,
        provenance_status="official",
        version="1.1.20",
    )
    pkg = SimpleNamespace(name="ros-humble-nav2-amcl")

    resolved = attach_resolved_metadata(pkg, baseline)

    assert pkg.version == "1.1.20"
    assert pkg.ecosystem == "apt"
    assert pkg.purl == "pkg:deb/ros-humble-nav2-amcl@1.1.20"
    assert pkg.resolved == resolved


def test_prefers_apt_baseline_name_for_ros_purl():
    baseline = SimpleNamespace(
        package_name="ros-humble-nav2-controller",
        baseline_source="package_manager",
        baseline_trust="high",
        baseline_available=True,
        provenance_status="official",
        version="1.1.20",
    )
    pkg = SimpleNamespace(name="nav2_controller")

    attach_resolved_metadata(pkg, baseline)

    assert pkg.name == "nav2_controller"
    assert pkg.purl == "pkg:deb/ros-humble-nav2-controller@1.1.20"
    assert pkg.resolved["name"] == "ros-humble-nav2-controller"


def test_attaches_resolved_metadata_to_dict_package_without_overwriting_existing_values():
    pkg = {
        "name": "PyYAML",
        "version": "5.3.1",
        "ecosystem": "pypi",
        "purl": "pkg:pypi/custom@5.3.1",
    }

    attach_resolved_metadata(pkg)

    assert pkg["purl"] == "pkg:pypi/custom@5.3.1"
    assert pkg["resolved"]["purl"] == "pkg:pypi/custom@5.3.1"


def test_enriches_dependency_dict_purls():
    pkg = {
        "name": "nav_stack",
        "depends": {
            "exec": [
                {"name": "PyYAML", "version": "5.3.1", "ecosystem": "pypi"},
                {"name": "ros-humble-nav2-amcl", "version": "1.1.20", "ecosystem": "ros"},
            ]
        },
    }

    enrich_dependency_purls(pkg)

    assert pkg["depends"]["exec"][0]["purl"] == "pkg:pypi/pyyaml@5.3.1"
    assert pkg["depends"]["exec"][1]["purl"] == "pkg:deb/ros-humble-nav2-amcl@1.1.20"


def test_cve_matching_branch_stage2_resolved_entries_get_purls():
    stage2 = {
        "packages": [
            {
                "name": "nav2_controller",
                "install_metadata": {"version": "1.1.20"},
                "resolved": {
                    "python3-yaml": {"pip": ["PyYAML==5.3.1"]},
                    "rclcpp": {"apt": ["ros-humble-rclcpp"], "ros": ["rclcpp"]},
                },
            }
        ]
    }

    enrich_stage2_purls(stage2)
    pkg = stage2["packages"][0]

    assert pkg["version"] == "1.1.20"
    assert pkg["ecosystem"] == "ros"
    assert pkg["purl"] == "pkg:deb/ros-humble-nav2-controller@1.1.20"
    assert pkg["resolved"]["python3-yaml"]["resolved_packages"] == [
        {
            "name": "PyYAML",
            "ecosystem": "pip",
            "version": "5.3.1",
            "purl": "pkg:pypi/pyyaml@5.3.1",
        }
    ]
    assert {
        item["purl"]
        for item in pkg["resolved"]["rclcpp"]["resolved_packages"]
    } == {"pkg:deb/ros-humble-rclcpp", "pkg:deb/rclcpp"}


def test_make_purl_uses_standard_osv_parseable_format():
    assert make_purl("PyYAML", "pip", "5.3.1") == "pkg:pypi/pyyaml@5.3.1"
    assert (
        make_purl("ros-humble-nav2-amcl", "apt", "1.1.20")
        == "pkg:deb/ros-humble-nav2-amcl@1.1.20"
    )


def test_stage2_package_gets_required_metadata_even_without_version():
    stage2 = {
        "packages": [
            {
                "name": "nav2_collision_monitor",
                "rosdep": ["rclcpp"],
                "resolved": {"rclcpp": {"apt": ["ros-humble-rclcpp"]}},
            }
        ]
    }

    enrich_stage2_purls(stage2)
    pkg = stage2["packages"][0]

    assert pkg["version"] == ""
    assert pkg["ecosystem"] == "ros"
    assert pkg["purl"] == "pkg:deb/ros-humble-nav2-collision-monitor"
    assert pkg["resolved"]["version"] == ""
    assert pkg["resolved"]["ecosystem"] == "ros"
    assert pkg["resolved"]["purl"] == "pkg:deb/ros-humble-nav2-collision-monitor"


def test_stage2_unknown_ecosystem_is_overwritten_when_package_is_ros_like():
    stage2 = {
        "packages": [
            {
                "name": "nav2_amcl",
                "version": "1.1.20",
                "ecosystem": "unknown",
                "rosdep": ["rclcpp"],
                "resolved": {"rclcpp": {"apt": ["ros-humble-rclcpp"]}},
            }
        ]
    }

    enrich_stage2_purls(stage2)
    pkg = stage2["packages"][0]

    assert pkg["ecosystem"] == "ros"
    assert pkg["purl"] == "pkg:deb/ros-humble-nav2-amcl@1.1.20"