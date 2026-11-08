from __future__ import annotations
from ros2_sbom.models.finding import EvidenceItem, FindingReport


class IntegrityFindingGenerator:
    def generate(self, pkg: dict) -> list[FindingReport]:
        status = pkg.get("security_status", {})
        ecosystem = pkg.get("ecosystem", "unknown")
        integrity_status = status.get("integrity_status", "")
        pkg_name = pkg.get("name", "")
        findings = []
        mismatches = [entry for entry in (pkg.get("file_hashes") or [])
                      if isinstance(entry, dict) and entry.get("integrity_status") == "mismatched"]
        affected_files = ([entry["path"] for entry in mismatches]
                          if mismatches else pkg.get("runtime_surface", {}).get("executables", []))
        affected_regions = [
            item for item in (pkg.get("affected_regions") or [])
            if isinstance(item, dict)
            and item.get("region_id")
            and (
                not item.get("file")
                or str(item.get("file")) in {str(path) for path in affected_files}
            )
        ]
        hash_evidence = [EvidenceItem(
            kind="hash_mismatch", source=entry["path"],
            detail=(f"baseline_sha256={entry.get('baseline_sha256')}; "
                    f"observed_sha256={entry.get('hash')}; "
                    f"baseline_source={entry.get('baseline_source')}"),
            confidence=0.95,
        ) for entry in mismatches]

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
                evidence=hash_evidence or [evidence],
                description=(
                    f"Package '{pkg_name}' has a file hash mismatch. "
                    "The inspected file differs from the recorded baseline, "
                    "indicating possible tampering."
                ),
                affected_files=affected_files,
                affected_regions=affected_regions,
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
                    "has a modified file — hash mismatch detected"
                ),
                confidence=0.98,
            )
            findings.append(FindingReport(
                finding_id="modified_known_package",
                package_name=pkg_name,
                severity="critical",
                confidence=0.98,
                evidence=hash_evidence or [evidence],
                description=(
                    f"Package '{pkg_name}' is a known package but its inspected files "
                    "differ from the recorded baseline. This does not establish malicious intent."
                ),
                affected_files=affected_files,
                affected_regions=affected_regions,
            ))

        return findings
