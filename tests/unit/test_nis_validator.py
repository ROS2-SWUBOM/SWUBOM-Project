from ros2_sbom.sbom.nis_validator import NISValidator


def _full_payload() -> dict:
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "serialNumber": "urn:uuid:1234",
        "metadata": {
            "timestamp": "2026-08-07T00:00:00+00:00",
            "authors": [{"name": "SWUBOM pipeline"}],
            "component": {
                "bom-ref": "product:nav2",
                "name": "Nav2 Navigation Stack",
                "version": "ROS 2 Humble",
            },
            "properties": [
                {"name": "nis:sbom_standard", "value": "NIS-SBOM 1.0 / CycloneDX 1.6"},
                {"name": "nis:sbom_type", "value": "Analyzed"},
                {"name": "nis:sbom_id", "value": "SWUBOM-20260807-000001"},
                {"name": "nis:vul_db", "value": "OSV, NVD(CVE)"},
            ],
        },
        "components": [
            {
                "name": "nav2_amcl",
                "version": "1.1.20",
                "purl": "pkg:deb/nav2_amcl@1.1.20",
                "bom-ref": "pkg:deb/nav2_amcl@1.1.20",
                "supplier": {"name": "Steve Macenski"},
                "hashes": [{"alg": "SHA-256", "content": "a" * 64}],
                "licenses": [{"license": {"name": "LGPL-2.1-or-later"}}],
                "properties": [
                    {"name": "nis:component_path", "value": "/ws/install/nav2_amcl"},
                    {"name": "nis:component_alias", "value": '["ros-humble-nav2-amcl"]'},
                ],
            }
        ],
        "dependencies": [
            {"ref": "product:nav2", "dependsOn": ["pkg:deb/nav2_amcl@1.1.20"]},
            {"ref": "pkg:deb/nav2_amcl@1.1.20", "dependsOn": []},
        ],
        "vulnerabilities": [
            {"id": "CVE-2024-38923", "ratings": [{"severity": "critical", "score": 9.8}]}
        ],
    }


def test_fully_populated_sbom_scores_all_ok() -> None:
    report = NISValidator().validate(_full_payload())

    assert report["summary"]["miss"] == 0
    assert report["summary"]["na"] == 1  # ④ SPDX Doc. ID
    assert report["summary"]["ok"] == 19
    assert report["summary"]["score_pct"] == 100.0


def test_report_has_all_20_items_in_order() -> None:
    report = NISValidator().validate({})
    assert [item["n"] for item in report["items"]] == list(range(1, 21))


def test_empty_sbom_scores_miss() -> None:
    report = NISValidator().validate({})
    by_n = {item["n"]: item for item in report["items"]}

    assert by_n[3]["status"] == "miss"   # serialNumber
    assert by_n[17]["status"] == "miss"  # timestamp
    assert by_n[4]["status"] == "na"     # SPDX


def test_partial_component_coverage_scores_part() -> None:
    payload = _full_payload()
    payload["components"].append({"name": "no_version_pkg", "bom-ref": "x"})
    report = NISValidator().validate(payload)
    by_n = {item["n"]: item for item in report["items"]}

    assert by_n[10]["status"] == "part"
    assert by_n[10]["coverage_pct"] == 50.0
    assert "1/2" in by_n[10]["detail"]


def test_vul_info_falls_back_to_cve_report() -> None:
    payload = _full_payload()
    payload.pop("vulnerabilities")
    report = NISValidator().validate(
        payload, cve_report={"packages_scanned": 40, "total_matches": 0}
    )
    by_n = {item["n"]: item for item in report["items"]}

    assert by_n[20]["status"] == "ok"
    assert "40" in by_n[20]["detail"]
