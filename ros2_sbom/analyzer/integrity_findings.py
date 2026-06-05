from __future__ import annotations
from ros2_sbom.models.finding import EvidenceItem, FindingReport


class IntegrityFindingGenerator:
    def generate(self, pkg: dict) -> list[FindingReport]:
        status = pkg.get("security_status", {})
        ecosystem = pkg.get("ecosystem", "unknown")
        integrity_status = status.get("integrity_status", "")
        pkg_name = pkg.get("name", "")
        findings = []

        # 1. hash_mismatch
        if integrity_status == "mismatched":
            evidence = EvidenceItem(
                kind="hash_mismatch",
                source="security_status.integrity_status",
                detail=f"File hash does not match recorded baseline for package '{pkg_name}'",
                confidence=0.95,
            )
            findings.append(FindingReport(
                finding_id="hash_mismatch",
                package_name=pkg_name,
                severity="high",
                confidence=0.95,
                evidence=[evidence],
                description=(
                    f"Package '{pkg_name}' has a file hash mismatch. "
                    "The installed binary differs from the recorded baseline, "
                    "indicating possible tampering."
                ),
                affected_files=pkg.get("runtime_surface", {}).get("executables", []),
            ))

        # 2. unverified_known_package
        if ecosystem != "unknown" and integrity_status == "no_baseline":
            evidence = EvidenceItem(
                kind="hash_mismatch",
                source="security_status.integrity_status",
                detail=f"No hash baseline exists for known package '{pkg_name}'",
                confidence=0.75,
            )
            findings.append(FindingReport(
                finding_id="unverified_known_package",
                package_name=pkg_name,
                severity="medium",
                confidence=0.75,
                evidence=[evidence],
                description=(
                    f"Package '{pkg_name}' is a known package (ecosystem: {ecosystem}) "
                    "but has no integrity baseline recorded. Cannot verify file integrity."
                ),
                affected_files=[],
            ))

        # 3. modified_known_package
        if ecosystem != "unknown" and integrity_status == "mismatched":
            evidence = EvidenceItem(
                kind="hash_mismatch",
                source="security_status.integrity_status",
                detail=(
                    f"Known package '{pkg_name}' (ecosystem: {ecosystem}) "
                    "has a modified binary — hash mismatch detected"
                ),
                confidence=0.98,
            )
            findings.append(FindingReport(
                finding_id="modified_known_package",
                package_name=pkg_name,
                severity="critical",
                confidence=0.98,
                evidence=[evidence],
                description=(
                    f"Package '{pkg_name}' is a known package but its installed files "
                    "differ from the official distribution. Possible supply chain compromise."
                ),
                affected_files=pkg.get("runtime_surface", {}).get("executables", []),
            ))

        return findings
