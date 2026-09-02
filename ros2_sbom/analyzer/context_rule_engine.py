"""
ros2_sbom/analyzer/context_rule_engine.py

Stage 4 context-based finding rule engine.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from ros2_sbom.models.finding import EvidenceItem, FindingReport


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RULES_PATH = PROJECT_ROOT / "config" / "finding_rules.yaml"
DEFAULT_ALLOWLIST_PATH = PROJECT_ROOT / "config" / "allowlist.yaml"

class ContextRuleEngine:
    def __init__(
        self,
        rules_path: str | Path = DEFAULT_RULES_PATH,
        allowlist_path: str | Path = DEFAULT_ALLOWLIST_PATH,
    ):
        self.rules_path = Path(rules_path)
        self.allowlist_path = Path(allowlist_path)
        self.rules = self._load_yaml(self.rules_path).get("rules", [])
        self.allowlist = self._load_yaml(self.allowlist_path)

    def evaluate(
        self,
        pkg: dict[str, Any],
        evidence: list[EvidenceItem],
    ) -> list[FindingReport]:
        package_name = str(pkg.get("name", ""))
        findings: list[FindingReport] = []

        for rule in self.rules:
            finding_id = rule.get("id", "")
            if not finding_id:
                continue

            if self._is_allowlisted(package_name, finding_id, rule):
                continue

            matched_evidence = self._match_rule(pkg, evidence, rule)
            threshold = int(rule.get("threshold", 1))

            if len(matched_evidence) < threshold:
                continue

            affected_files = sorted({
                item.source.split(":", 1)[0]
                for item in matched_evidence
                if item.source
            })

            findings.append(
                FindingReport(
                    finding_id=finding_id,
                    package_name=package_name,
                    severity=rule.get("severity", "medium"),
                    confidence=self._confidence(rule, matched_evidence),
                    evidence=matched_evidence,
                    description=rule.get("description", ""),
                    affected_files=affected_files,
                    fp_controls=self._fp_controls(package_name, finding_id, rule),
                )
            )

        return findings

    def _match_rule(
        self,
        pkg: dict[str, Any],
        evidence: list[EvidenceItem],
        rule: dict[str, Any],
    ) -> list[EvidenceItem]:
        matched: list[EvidenceItem] = []

        for condition in rule.get("conditions", []):
            evidence_kind = condition.get("evidence_kind")
            field = condition.get("field")

            if evidence_kind:
                matched.extend(
                    item
                    for item in evidence
                    if self._matches_evidence_condition(item, condition)
                )

            if field:
                if self._matches_field_condition(pkg, condition):
                    matched.append(
                        EvidenceItem(
                            kind="field_match",
                            source=field,
                            detail=(
                                f"{field} == "
                                f"{condition.get('value')}"
                            ),
                            confidence=float(rule.get("confidence", 0.7)),
                        )
                    )

        return self._dedupe_evidence(matched)

    def _matches_evidence_condition(
        self,
        item: EvidenceItem,
        condition: dict[str, Any],
    ) -> bool:
        expected_kind = condition.get("evidence_kind")
        if expected_kind and item.kind != expected_kind:
            return False

        keyword_category = condition.get("keyword_category")
        if keyword_category:
            return self._evidence_has_keyword_category(item, keyword_category)

        return True

    def _evidence_has_keyword_category(
        self,
        item: EvidenceItem,
        keyword_category: str,
    ) -> bool:
        haystack = f"{item.source} {item.detail}".lower()

        category_markers = {
            "network": (
                "network",
                "socket",
                "requests",
                "urllib",
                "http.client",
                "paramiko",
            ),
            "subprocess": (
                "subprocess",
                "os.system",
                "os.popen",
                "popen",
                "shell",
            ),
            "filesystem": (
                "filesystem",
                "os.chmod",
                "os.chown",
                "os.rename",
                "os.remove",
                "os.symlink",
                "shutil.",
                "write_text",
                "write_bytes",
            ),
            "obfuscation": (
                "base64",
                "eval(",
                "exec(",
                "__import__",
                "obfuscation",
            ),
        }

        markers = category_markers.get(keyword_category, (keyword_category,))
        return any(marker in haystack for marker in markers)

    def _matches_field_condition(
        self,
        pkg: dict[str, Any],
        condition: dict[str, Any],
    ) -> bool:
        field = condition.get("field", "")
        expected = condition.get("value")

        actual = self._get_nested(pkg, field)
        return actual == expected

    def _get_nested(self, data: dict[str, Any], dotted_path: str) -> Any:
        current: Any = data

        for part in dotted_path.split("."):
            if not isinstance(current, dict):
                return None
            current = current.get(part)

        return current

    def _is_allowlisted(
        self,
        package_name: str,
        finding_id: str,
        rule: dict[str, Any],
    ) -> bool:
        exceptions = self.allowlist.get("exceptions", {})
        if package_name in exceptions.get(finding_id, []):
            return True

        allowlist_key = rule.get("allowlist_key")
        if allowlist_key and package_name in self.allowlist.get(allowlist_key, []):
            return True

        return False

    def _fp_controls(
        self,
        package_name: str,
        finding_id: str,
        rule: dict[str, Any],
    ) -> list[str]:
        controls: list[str] = []

        allowlist_key = rule.get("allowlist_key")
        if allowlist_key:
            controls.append(f"allowlist_checked:{allowlist_key}")

        if not self._is_allowlisted(package_name, finding_id, rule):
            controls.append("no_allowlist_match")

        return controls

    def _confidence(
        self,
        rule: dict[str, Any],
        evidence: list[EvidenceItem],
    ) -> float:
        base = float(rule.get("confidence", 0.7))
        if not evidence:
            return base

        avg_evidence = sum(item.confidence for item in evidence) / len(evidence)
        return min(1.0, max(0.0, (base + avg_evidence) / 2.0))

    def _dedupe_evidence(
        self,
        evidence: list[EvidenceItem],
    ) -> list[EvidenceItem]:
        seen: set[tuple[str, str, str]] = set()
        result: list[EvidenceItem] = []

        for item in evidence:
            key = (item.kind, item.source, item.detail)
            if key in seen:
                continue
            seen.add(key)
            result.append(item)

        return result

    def _load_yaml(self, path: Path) -> dict[str, Any]:
        if not path.exists():
            return {}

        with path.open("r", encoding="utf-8") as file:
            data = yaml.safe_load(file) or {}

        if not isinstance(data, dict):
            return {}

        return data