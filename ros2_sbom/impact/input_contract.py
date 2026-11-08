"""
ros2_sbom/impact/input_contract.py

Stage 5 입력 계약 검증 (은아 담당).

Stage 5 가 그래프를 만들기 전에, 입력 3종이 계약(#3)을 지키는지 검증하고
문제가 있으면 즉시(fail-fast) 명확한 메시지로 중단한다.
재희의 graph 구현은 "검증을 통과한 입력"만 받는다고 가정할 수 있다.

검증 대상:
    stage2_metadata.json   (필수)
    stage4_findings.json    (필수)
    runtime_graph.json      (선택 — 있으면 검증, 없으면 static 모드)
    critical_interfaces.yaml(필수)

설계:
    - detail 문자열 재파싱 금지 → 구조화 필드 존재만 확인 (#3)
    - 경고(warning)와 오류(error)를 구분. 오류만 fail-fast.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ValidationResult:
    ok: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def error(self, msg: str) -> None:
        self.ok = False
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def merge(self, other: "ValidationResult") -> None:
        if not other.ok:
            self.ok = False
        self.errors.extend(other.errors)
        self.warnings.extend(other.warnings)

    def raise_if_failed(self) -> None:
        if not self.ok:
            detail = "\n".join(f"  - {e}" for e in self.errors)
            raise ValueError(
                f"Stage 5 입력 계약 검증 실패 ({len(self.errors)}건):\n{detail}"
            )

    def report(self) -> str:
        lines = []
        if self.errors:
            lines.append(f"[오류 {len(self.errors)}건]")
            lines += [f"  ✗ {e}" for e in self.errors]
        if self.warnings:
            lines.append(f"[경고 {len(self.warnings)}건]")
            lines += [f"  ! {w}" for w in self.warnings]
        if not self.errors and not self.warnings:
            lines.append("입력 계약 검증 통과 (오류/경고 없음)")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# 개별 파일 검증
# ---------------------------------------------------------------------------

# stage2 패키지 필수/권장 필드 (#3)
_STAGE2_PKG_REQUIRED = ["name", "runtime_surface"]
_STAGE2_PKG_RECOMMENDED = ["version", "ecosystem", "purl", "resolved", "rosdep"]
_RUNTIME_SURFACE_FIELDS = [
    "executables", "libraries", "launch_files",
    "plugin_xml_files", "plugin_libraries", "python_files",
]

# stage4 finding 필수 필드 (#3)
_FINDING_REQUIRED = ["report_id", "finding_id", "package_name", "severity", "confidence"]


def validate_stage2(data: dict[str, Any]) -> ValidationResult:
    r = ValidationResult()
    packages = data.get("packages")
    if not isinstance(packages, list):
        r.error("stage2: 'packages' 리스트가 없습니다.")
        return r
    if not packages:
        r.warn("stage2: packages 가 비어 있습니다.")

    seen_names: set[str] = set()
    for i, pkg in enumerate(packages):
        if not isinstance(pkg, dict):
            r.error(f"stage2: packages[{i}] 가 객체가 아닙니다.")
            continue
        name = pkg.get("name")
        for fld in _STAGE2_PKG_REQUIRED:
            if fld not in pkg:
                r.error(f"stage2: '{name or i}' 에 필수 필드 '{fld}' 없음.")
        if name in seen_names:
            r.warn(f"stage2: 패키지 이름 중복 '{name}'.")
        seen_names.add(name)

        # runtime_surface 하위 필드 (경고 수준 — 없으면 그래프가 얕아짐)
        rs = pkg.get("runtime_surface", {})
        if isinstance(rs, dict):
            for fld in _RUNTIME_SURFACE_FIELDS:
                if fld not in rs:
                    r.warn(f"stage2: '{name}' runtime_surface 에 '{fld}' 없음.")
        else:
            r.error(f"stage2: '{name}' runtime_surface 가 객체가 아닙니다.")

        # 권장 필드 (없으면 경고 — purl 없으면 dependency edge 약해짐, #7)
        for fld in _STAGE2_PKG_RECOMMENDED:
            if fld not in pkg:
                r.warn(f"stage2: '{name}' 권장 필드 '{fld}' 없음.")

    return r


def validate_stage4(data: dict[str, Any]) -> ValidationResult:
    r = ValidationResult()
    findings = data.get("findings")
    if not isinstance(findings, list):
        r.error("stage4: 'findings' 리스트가 없습니다.")
        return r

    seen_report_ids: set[str] = set()
    for i, f in enumerate(findings):
        if not isinstance(f, dict):
            r.error(f"stage4: findings[{i}] 가 객체가 아닙니다.")
            continue
        for fld in _FINDING_REQUIRED:
            if fld not in f:
                r.error(f"stage4: findings[{i}] 에 필수 필드 '{fld}' 없음.")

        rid = f.get("report_id")
        if rid:
            if rid in seen_report_ids:
                # report_id 는 고유해야 그래프 노드 충돌이 없음 (#5)
                r.error(f"stage4: report_id 중복 '{rid}'.")
            seen_report_ids.add(rid)

        # severity 값 유효성
        sev = f.get("severity")
        if sev is not None and sev not in (
            "critical", "high", "medium", "low", "info"
        ):
            r.error(f"stage4: findings[{i}] severity 값 '{sev}' 이 유효하지 않음.")

        # confidence 범위
        conf = f.get("confidence")
        if conf is not None:
            try:
                cf = float(conf)
                if not (0.0 <= cf <= 1.0):
                    r.error(f"stage4: findings[{i}] confidence {cf} 가 0~1 범위 밖.")
            except (TypeError, ValueError):
                r.error(f"stage4: findings[{i}] confidence 가 숫자가 아님.")

        # affected_files 있으면 file 단위 매핑 가능 (#8) — 없으면 경고
        if not f.get("affected_files") and not f.get("affected_components"):
            r.warn(
                f"stage4: findings[{i}] '{f.get('finding_id')}' 에 "
                "affected_files/affected_components 없음 → package 단위로만 연결됨."
            )

        regions = f.get("affected_regions", [])
        if regions and not isinstance(regions, list):
            r.error(f"stage4: findings[{i}] affected_regions 가 리스트가 아님.")
        for j, region in enumerate(regions if isinstance(regions, list) else []):
            if not isinstance(region, dict) or not region.get("region_id"):
                r.error(
                    f"stage4: findings[{i}] affected_regions[{j}] 에 region_id 없음."
                )

    return r


def validate_runtime_graph(data: dict[str, Any]) -> ValidationResult:
    """runtime_graph 는 선택 입력. 있으면 구조를 검증한다 (#3)."""
    r = ValidationResult()
    nodes = data.get("nodes")
    if not isinstance(nodes, list):
        r.error("runtime_graph: 'nodes' 리스트가 없습니다.")
        return r

    for i, n in enumerate(nodes):
        if not isinstance(n, dict):
            r.error(f"runtime_graph: nodes[{i}] 가 객체가 아닙니다.")
            continue
        if "node" not in n:
            r.error(f"runtime_graph: nodes[{i}] 에 'node' 필드 없음.")
        # publishers/subscribers 등은 리스트여야 함
        for fld in ("publishers", "subscribers", "services",
                    "action_servers", "action_clients"):
            v = n.get(fld, [])
            if v is not None and not isinstance(v, list):
                r.error(f"runtime_graph: nodes[{i}] '{fld}' 가 리스트가 아님.")

    remaps = data.get("remappings", [])
    if remaps and not isinstance(remaps, list):
        r.error("runtime_graph: 'remappings' 가 리스트가 아닙니다.")
    capture = data.get("capture")
    if capture is not None:
        if not isinstance(capture, dict):
            r.error("runtime_graph: capture must be an object.")
        elif capture.get("coverage") not in {
            "partial", "complete", "scoped_complete"
        }:
            r.error(
                "runtime_graph: capture.coverage must be partial, complete, "
                "or scoped_complete."
            )
        else:
            missing = capture.get("missing_components", [])
            if not isinstance(missing, list):
                r.error("runtime_graph: capture.missing_components must be a list.")
            if capture.get("coverage") == "scoped_complete":
                scope = capture.get("scope")
                if not isinstance(scope, dict):
                    r.error("runtime_graph: scoped_complete requires capture.scope.")
                else:
                    if not isinstance(scope.get("nodes"), list) or not scope.get("nodes"):
                        r.error("runtime_graph: scoped_complete scope.nodes is required.")
                    if not isinstance(scope.get("interfaces"), list) or not scope.get("interfaces"):
                        r.error("runtime_graph: scoped_complete scope.interfaces is required.")
    return r


def validate_critical_config(data: dict[str, Any]) -> ValidationResult:
    r = ValidationResult()
    interfaces = data.get("interfaces")
    if not isinstance(interfaces, list) or not interfaces:
        r.error("critical_interfaces: 'interfaces' 리스트가 비었거나 없습니다.")
        return r

    valid_kinds = {"topic", "service", "action"}
    valid_crit = {"critical", "high", "medium", "low"}
    for i, itf in enumerate(interfaces):
        name = itf.get("name")
        if not name:
            r.error(f"critical_interfaces[{i}]: 'name' 없음.")
        kind = itf.get("kind")
        if kind not in valid_kinds:
            r.error(f"critical_interfaces '{name}': kind '{kind}' 무효 "
                    f"(topic/service/action 중 하나).")
        crit = itf.get("criticality")
        if crit not in valid_crit:
            r.warn(f"critical_interfaces '{name}': criticality '{crit}' 비표준.")
        w = itf.get("weight")
        try:
            wf = float(w)
            if not (0.0 <= wf <= 1.0):
                r.error(f"critical_interfaces '{name}': weight {wf} 0~1 범위 밖.")
        except (TypeError, ValueError):
            r.error(f"critical_interfaces '{name}': weight 가 숫자가 아님.")
    r.merge(_validate_artifact_consumer_map(data.get("artifact_consumer_map")))
    r.merge(_validate_artifact_region_map(data.get("artifact_region_map")))
    return r


def _validate_artifact_consumer_map(value: Any) -> ValidationResult:
    r = ValidationResult()
    if value is None:
        return r
    if not isinstance(value, dict) or not isinstance(value.get("mappings"), list):
        r.error("artifact_consumer_map: mappings 리스트가 필요합니다.")
        return r
    for i, item in enumerate(value["mappings"]):
        if not isinstance(item, dict):
            r.error(f"artifact_consumer_map: mappings[{i}] 가 객체가 아님.")
            continue
        for field_name in ("basename", "consumer_package", "consumer_node"):
            if not str(item.get(field_name) or "").strip():
                r.error(
                    f"artifact_consumer_map: mappings[{i}] 에 {field_name} 없음."
                )
    return r


def _validate_artifact_region_map(value: Any) -> ValidationResult:
    r = ValidationResult()
    if value is None:
        return r
    if not isinstance(value, dict) or not isinstance(value.get("mappings"), list):
        r.error("artifact_region_map: mappings 리스트가 필요합니다.")
        return r
    for i, item in enumerate(value["mappings"]):
        if not isinstance(item, dict) or not item.get("basename"):
            r.error(f"artifact_region_map: mappings[{i}] 에 basename 없음.")
            continue
        regions = item.get("regions")
        if not isinstance(regions, list) or not regions:
            r.error(f"artifact_region_map: mappings[{i}] regions 가 비었음.")
            continue
        seen: set[str] = set()
        for j, region in enumerate(regions):
            if not isinstance(region, dict):
                r.error(f"artifact_region_map: regions[{j}] 가 객체가 아님.")
                continue
            region_id = str(region.get("region_id") or "").strip()
            if not region_id:
                r.error(f"artifact_region_map: regions[{j}] region_id 없음.")
            elif region_id in seen:
                r.error(f"artifact_region_map: region_id 중복 '{region_id}'.")
            seen.add(region_id)
            for field_name in ("consumer_package", "consumer_node"):
                if not str(region.get(field_name) or "").strip():
                    r.error(
                        f"artifact_region_map: regions[{j}] 에 {field_name} 없음."
                    )
    return r


# ---------------------------------------------------------------------------
# 통합 진입점
# ---------------------------------------------------------------------------

def validate_all(
    stage2: dict,
    stage4: dict,
    critical_config: dict,
    runtime_graph: dict | None = None,
) -> ValidationResult:
    """
    Stage 5 입력 전체 검증. runtime_graph 는 None 이면 건너뛴다(static 모드).
    """
    result = ValidationResult()
    result.merge(validate_stage2(stage2))
    result.merge(validate_stage4(stage4))
    result.merge(validate_critical_config(critical_config))

    if runtime_graph is not None:
        result.merge(validate_runtime_graph(runtime_graph))
    else:
        result.warn(
            "runtime_graph 없음 → static 모드. "
            "topic 연결이 launch/AST 추론에 의존하므로 confidence 가 낮아질 수 있음."
        )

    # 교차 검증: stage4 finding 의 package_name 이 stage2 에 존재하는가
    stage2_names = {p.get("name") for p in stage2.get("packages", [])}
    for f in stage4.get("findings", []):
        pkg = f.get("package_name")
        if pkg and pkg not in stage2_names:
            result.warn(
                f"교차검증: finding 의 package '{pkg}' 가 stage2 에 없음 → "
                "unmapped_findings 로 처리될 것."
            )

    return result


# ---------------------------------------------------------------------------
# 파일 로더 (편의)
# ---------------------------------------------------------------------------

def load_json(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_yaml(path: str | Path) -> dict:
    import yaml
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}


def extract_findings(stage4: dict[str, Any]) -> list[dict[str, Any]]:
    findings = stage4.get("findings", [])
    if not isinstance(findings, list):
        return []
    return [finding for finding in findings if isinstance(finding, dict)]

