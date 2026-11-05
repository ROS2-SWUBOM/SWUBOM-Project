from __future__ import annotations

from typing import Any

from ros2_sbom.models.security_status import SecurityStatus


class SecurityStatusEnricher:
    def enrich_security_status(self, pkg: Any) -> SecurityStatus:
        status = SecurityStatus(
            provenance_status=self._provenance(pkg),
            integrity_status=self._integrity(pkg),
            runtime_surface_status=self._runtime_surface(pkg),
            behavior_evidence_status="none",
        )
        if status.runtime_surface_status in {"changed", "suspicious"}:
            status.behavior_evidence_status = "weak"

        status.derived_label = self.derive_label(pkg, status)
        pkg.security_status = status
        return status

    def derive_label(self, pkg: Any, status: SecurityStatus) -> str:
        ecosystem = getattr(pkg, "ecosystem", "unknown") or "unknown"

        if ecosystem != "unknown":
            if status.integrity_status == "matched":
                return "known_unmodified_package"
            if status.integrity_status == "mismatched":
                return "known_modified_content"
            return "known_unverified_package"

        if (
            status.integrity_status == "mismatched"
            and status.runtime_surface_status in {"changed", "suspicious"}
        ):
            return "modified_unknown_package"

        return "unknown_unverified_package"

    def _provenance(self, pkg: Any) -> str:
        baseline = getattr(pkg, "baseline", None)
        return (
            getattr(baseline, "provenance_status", None)
            or getattr(pkg, "provenance_status", None)
            or "unknown"
        )

    def _integrity(self, pkg: Any) -> str:
        file_hashes = getattr(pkg, "file_hashes", None) or []
        statuses = {getattr(h, "integrity_status", "unverified") for h in file_hashes}

        if "mismatched" in statuses:
            return "mismatched"
        if statuses == {"matched"}:
            return "matched"
        if "no_baseline" in statuses:
            return "no_baseline"

        baseline = getattr(pkg, "baseline", None)
        if baseline is None or getattr(baseline, "baseline_available", False) is False:
            return "no_baseline"

        return "unverified"

    def _runtime_surface(self, pkg: Any) -> str:
        surface = getattr(pkg, "runtime_surface", None)
        if surface is None:
            return "none"

        diff = getattr(surface, "baseline_diff", None)
        added = getattr(diff, "added", None) if diff is not None else None
        removed = getattr(diff, "removed", None) if diff is not None else None

        if added or removed:
            return "changed"

        if getattr(pkg, "ecosystem", "unknown") == "unknown" and self._has_surface(surface):
            return "suspicious"

        return "unchanged" if self._has_surface(surface) else "none"

    def _has_surface(self, surface: Any) -> bool:
        fields = (
            "executables",
            "libraries",
            "launch_files",
            "plugin_xml",
            "plugin_libraries",
            "python_files",
            "message_interfaces",
            "configuration_files",
        )
        return any(bool(getattr(surface, field, None)) for field in fields)


def enrich_security_status(pkg: Any) -> SecurityStatus:
    return SecurityStatusEnricher().enrich_security_status(pkg)


def derive_label(pkg: Any, status: SecurityStatus) -> str:
    return SecurityStatusEnricher().derive_label(pkg, status)
