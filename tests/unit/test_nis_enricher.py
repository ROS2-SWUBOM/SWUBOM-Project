import json

from ros2_sbom.sbom.nis_enricher import NISEnricher


def _stage2() -> dict:
    return {
        "workspace": "/nonexistent/src",
        "packages": [
            {
                "name": "nav2_amcl",
                "depends": {
                    "build": [{"name": "nav2_util"}, {"name": "rclcpp"}],
                    "exec": [{"name": "nav2_util"}],
                },
                "install_metadata": {
                    "version": "1.1.20",
                    "install_path": "/ws/install/nav2_amcl",
                },
                "file_hashes": [
                    {"path": "/ws/install/nav2_amcl/amcl", "hash": "a" * 64},
                    {"path": "/ws/install/nav2_amcl/lib.so", "hash": "b" * 64},
                ],
            },
            {"name": "nav2_util", "depends": {}, "install_metadata": {}},
        ],
    }


def _payload() -> dict:
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "components": [
            {"type": "library", "name": "nav2_amcl", "purl": "pkg:deb/nav2_amcl",
             "bom-ref": "pkg:deb/nav2_amcl"},
            {"type": "library", "name": "nav2_util", "purl": "pkg:deb/nav2_util@1.1.20",
             "bom-ref": "pkg:deb/nav2_util@1.1.20", "version": "1.1.20"},
        ],
    }


def _enrich(payload=None, stage2=None) -> dict:
    return NISEnricher().enrich(
        payload or _payload(),
        stage2_data=stage2 or _stage2(),
        workspace_src=None,
    )


def test_metadata_gets_nis_document_fields() -> None:
    result = _enrich()

    assert result["serialNumber"].startswith("urn:uuid:")
    metadata = result["metadata"]
    assert metadata["timestamp"]
    assert metadata["authors"][0]["name"] == "SWUBOM pipeline"
    assert metadata["component"]["name"] == "Nav2 Navigation Stack"

    props = {p["name"]: p["value"] for p in metadata["properties"]}
    assert props["nis:sbom_type"] == "Analyzed"
    assert "CycloneDX" in props["nis:sbom_standard"]
    # SBOM ID: 기업명-생성년월일-일련번호(6자리)
    org, date, seq = props["nis:sbom_id"].split("-")
    assert org == "SWUBOM" and len(date) == 8 and len(seq) == 6


def test_component_version_backfilled_from_install_metadata() -> None:
    result = _enrich()
    amcl = result["components"][0]

    assert amcl["version"] == "1.1.20"
    assert amcl["purl"] == "pkg:deb/nav2_amcl@1.1.20"


def test_component_hash_path_alias() -> None:
    result = _enrich()
    amcl = result["components"][0]

    assert amcl["hashes"][0]["alg"] == "SHA-256"
    assert len(amcl["hashes"][0]["content"]) == 64

    props = {p["name"]: p["value"] for p in amcl["properties"]}
    assert props["nis:component_path"] == "/ws/install/nav2_amcl"
    assert json.loads(props["nis:component_alias"]) == ["ros-humble-nav2-amcl"]
    assert props["nis:file_hash_count"] == "2"


def test_manifest_hash_is_order_independent() -> None:
    hashes = [
        {"path": "/b", "hash": "2" * 64},
        {"path": "/a", "hash": "1" * 64},
    ]
    digest_one, _ = NISEnricher._manifest_hash(hashes)
    digest_two, _ = NISEnricher._manifest_hash(list(reversed(hashes)))
    assert digest_one == digest_two


def test_dependency_graph_links_internal_components_only() -> None:
    result = _enrich()
    dependencies = {entry["ref"]: entry["dependsOn"] for entry in result["dependencies"]}

    # 제품 → 전체 컴포넌트 (bom-ref는 CVE affects 참조 안정성을 위해 원본 유지)
    product_ref = result["metadata"]["component"]["bom-ref"]
    assert set(dependencies[product_ref]) == {
        "pkg:deb/nav2_amcl",
        "pkg:deb/nav2_util@1.1.20",
    }
    # nav2_amcl → nav2_util (rclcpp은 SBOM 외부라 제외)
    assert dependencies["pkg:deb/nav2_amcl"] == ["pkg:deb/nav2_util@1.1.20"]


def test_supplier_and_license_backfilled_from_package_xml(tmp_path) -> None:
    pkg_dir = tmp_path / "nav2_amcl"
    pkg_dir.mkdir()
    (pkg_dir / "package.xml").write_text(
        """<?xml version="1.0"?>
        <package format="3">
          <name>nav2_amcl</name>
          <version>1.1.99</version>
          <license>LGPL-2.1-or-later</license>
          <maintainer email="steve@openrobotics.org">Steve Macenski</maintainer>
        </package>""",
        encoding="utf-8",
    )

    payload = {
        "components": [{"type": "library", "name": "nav2_amcl",
                        "purl": "pkg:deb/nav2_amcl", "bom-ref": "pkg:deb/nav2_amcl"}]
    }
    result = NISEnricher().enrich(payload, stage2_data={}, workspace_src=tmp_path)
    amcl = result["components"][0]

    assert amcl["version"] == "1.1.99"
    assert amcl["licenses"][0]["license"]["name"] == "LGPL-2.1-or-later"
    assert amcl["supplier"]["name"] == "Steve Macenski"
    assert amcl["supplier"]["contact"][0]["email"] == "steve@openrobotics.org"


def test_enrich_is_idempotent() -> None:
    enricher = NISEnricher()
    result = enricher.enrich(_payload(), stage2_data=_stage2())
    serial = result["serialNumber"]
    again = enricher.enrich(result, stage2_data=_stage2())

    assert again["serialNumber"] == serial
    props = [p["name"] for p in again["metadata"]["properties"]]
    assert props.count("nis:sbom_id") == 1
    amcl_props = [p["name"] for p in again["components"][0]["properties"]]
    assert amcl_props.count("nis:component_path") == 1
