from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "run_d2_overlay.py"
SPEC = spec_from_file_location("run_d2_overlay", SCRIPT)
assert SPEC and SPEC.loader
MODULE = module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def _finding(package_name: str, finding_id: str) -> dict:
    return {"package_name": package_name, "finding_id": finding_id}


def test_status_finding_is_preserved_but_not_scored():
    all_findings, scored, status = MODULE.classify_findings([
        _finding("nav2_amcl", "unverified_known_package"),
    ])

    assert all_findings == {"nav2_amcl": {"unverified_known_package"}}
    assert scored == {}
    assert status == {"nav2_amcl": {"unverified_known_package"}}


def test_security_finding_remains_scorable():
    _, scored, status = MODULE.classify_findings([
        _finding("nav2_amcl", "suspicious_subprocess_behavior"),
    ])

    assert scored == {"nav2_amcl": {"suspicious_subprocess_behavior"}}
    assert status == {}


def test_mixed_findings_are_partitioned_without_data_loss():
    findings = [
        _finding("d2_unknown_subprocess", "unverified_known_package"),
        _finding("d2_unknown_subprocess", "suspicious_subprocess_behavior"),
        _finding("d2_unknown_subprocess", "unexpected_native_extension"),
    ]

    all_findings, scored, status = MODULE.classify_findings(findings)

    assert all_findings["d2_unknown_subprocess"] == {
        "unverified_known_package",
        "suspicious_subprocess_behavior",
        "unexpected_native_extension",
    }
    assert scored["d2_unknown_subprocess"] == {
        "suspicious_subprocess_behavior",
        "unexpected_native_extension",
    }
    assert status["d2_unknown_subprocess"] == {"unverified_known_package"}


def test_duplicate_findings_are_deduplicated():
    finding = _finding("nav2_amcl", "unverified_known_package")

    all_findings, scored, status = MODULE.classify_findings([finding, finding])

    assert all_findings == {"nav2_amcl": {"unverified_known_package"}}
    assert scored == {}
    assert status == {"nav2_amcl": {"unverified_known_package"}}


def test_status_only_nav2_package_is_true_negative():
    _, scored, _ = MODULE.classify_findings([
        _finding("nav2_amcl", "unverified_known_package"),
    ])

    confusion = MODULE.calculate_package_confusion(
        malicious_pkgs={"d2_unknown_subprocess"},
        negative_pkgs={"nav2_amcl"},
        detected_scored={
            **scored,
            "d2_unknown_subprocess": {"suspicious_subprocess_behavior"},
        },
    )

    assert confusion == (1, 0, 0, 1)


def test_unexpected_security_finding_on_negative_is_false_positive():
    _, scored, _ = MODULE.classify_findings([
        _finding("nav2_amcl", "suspicious_subprocess_behavior"),
    ])

    confusion = MODULE.calculate_package_confusion(
        malicious_pkgs=set(),
        negative_pkgs={"nav2_amcl"},
        detected_scored=scored,
    )

    assert confusion == (0, 1, 0, 0)
