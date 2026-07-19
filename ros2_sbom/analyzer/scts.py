"""SCTS (Supply Chain Trust Score) aggregation for Stage 4.5.

Weighted average across six dimensions (provenance, integrity,
runtime surface, behavior evidence, dependency completeness,
impact exposure) into a single per-package score.

Stage: 4.5
Depends on:
    - Stage 2 metadata (security_status fields)
    - Stage 5 impact map (optional, for impact_exposure)
Called by:
    - scripts/run_stage4_5.py
    - ros2_sbom.report.scts_calculator
"""

from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class SCTSReport:
    package_name: str
    provenance: float
    integrity: float
    runtime_surface: float
    behavior_evidence: float
    dependency_completeness: float
    impact_exposure: float
    weighted_total: float
    weight_basis: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "package_name": self.package_name,
            "scores": {
                "provenance": round(self.provenance, 4),
                "integrity": round(self.integrity, 4),
                "runtime_surface": round(self.runtime_surface, 4),
                "behavior_evidence": round(self.behavior_evidence, 4),
                "dependency_completeness": round(self.dependency_completeness, 4),
                "impact_exposure": round(self.impact_exposure, 4),
            },
            "weighted_total": round(self.weighted_total, 4),
            "weight_basis": self.weight_basis,
        }


def calculate_scts() -> dict[str, str]:
    """[Placeholder] Return a scaffolding status marker for the SCTS module.

    Kept as a structural marker so ``test_pipeline_structure`` can verify
    the module is exposed. Real SCTS logic lives in ``SCTSAggregator``.
    """
    return {"stage": "3.5", "status": "available"}


class SCTSAggregator:
    WEIGHTS = {
        "provenance": 0.25,
        "integrity": 0.25,
        "runtime_surface": 0.20,
        "behavior_evidence": 0.15,
        "dependency_completeness": 0.10,
        "impact_exposure": 0.05,
    }

    def aggregate(self, pkg: dict, impact_map: dict | None = None) -> SCTSReport:
        name = pkg.get("name", "")
        p = self._provenance_score(pkg)
        i = self._integrity_score(pkg)
        r = self._runtime_surface_score(pkg)
        b = self._behavior_evidence_score(pkg)
        d = self._dependency_completeness_score(pkg)
        e = self._impact_exposure_score(name, impact_map)

        total = (
            p * self.WEIGHTS["provenance"]
            + i * self.WEIGHTS["integrity"]
            + r * self.WEIGHTS["runtime_surface"]
            + b * self.WEIGHTS["behavior_evidence"]
            + d * self.WEIGHTS["dependency_completeness"]
            + e * self.WEIGHTS["impact_exposure"]
        )

        return SCTSReport(
            package_name=name,
            provenance=p,
            integrity=i,
            runtime_surface=r,
            behavior_evidence=b,
            dependency_completeness=d,
            impact_exposure=e,
            weighted_total=total,
            weight_basis=dict(self.WEIGHTS),
        )

    def _provenance_score(self, pkg: dict) -> float:
        status = pkg.get("security_status", {}) or {}
        prov = status.get("provenance_status", "unknown")
        return {"official": 1.0, "local": 0.5, "unknown": 0.0}.get(prov, 0.0)

    def _integrity_score(self, pkg: dict) -> float:
        status = pkg.get("security_status", {}) or {}
        integ = status.get("integrity_status", "unverified")
        return {"matched": 1.0, "no_baseline": 0.5, "unverified": 0.3, "mismatched": 0.0}.get(integ, 0.3)

    def _runtime_surface_score(self, pkg: dict) -> float:
        status = pkg.get("security_status", {}) or {}
        rs = status.get("runtime_surface_status", "unknown")
        return {"expected": 1.0, "unchanged": 1.0, "changed": 0.4, "suspicious": 0.1, "unknown": 0.3}.get(rs, 0.3)

    def _behavior_evidence_score(self, pkg: dict) -> float:
        status = pkg.get("security_status", {}) or {}
        beh = status.get("behavior_evidence_status", "none")
        return {"none": 1.0, "weak": 0.6, "moderate": 0.3, "strong": 0.0}.get(beh, 1.0)

    def _dependency_completeness_score(self, pkg: dict) -> float:
        deps = pkg.get("resolved_dependencies", []) or []
        if not deps:
            return 1.0
        resolved = [
            d for d in deps
            if (isinstance(d, dict) and d.get("ecosystem", "unknown") != "unknown")
            or isinstance(d, str)
        ]
        return round(len(resolved) / len(deps), 4)

    def _impact_exposure_score(self, pkg_name: str, impact_map: dict | None) -> float:
        if not impact_map:
            return 0.0
        package_impacts = impact_map.get("packages", impact_map)
        if not isinstance(package_impacts, dict):
            return 0.0

        pkg_impacts = package_impacts.get(pkg_name, [])
        if not pkg_impacts:
            return 0.0
        max_score = max(
            (item.get("impact_score", 0.0) for item in pkg_impacts), default=0.0
        )
        return max(0.0, 1.0 - max_score)

    def aggregate_all(self, stage2_data: dict, impact_map: dict | None = None) -> list[SCTSReport]:
        return [
            self.aggregate(pkg, impact_map)
            for pkg in stage2_data.get("packages", [])
        ]
