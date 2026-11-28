#!/usr/bin/env python3
"""파이프라인 산출물 → 대시보드 데이터 계약(JSON) 변환.

대시보드(dashboard/)는 public/data/*.json 을 소비한다 (계약: dashboard/src/api/types.ts).
이 스크립트가 파이프라인 내부 스키마와 대시보드 사이의 유일한 어댑터이므로,
Stage 산출물이 바뀌면 여기만 고치면 된다.

입력 (output/):
  stage2_metadata.enriched.json   필수 — 패키지 인벤토리·runtime surface·보안 상태
  cve_findings.json               선택 — vulnerable 플래그·CVE 진단
  stage5_impact.json              선택 — 그래프 노드/엣지 수·도달성 (--impact-file로 재정의)
  stage4_findings.json            선택 — 행동 기반 진단 (--stage4로 재정의, D2 overlay 지원)
  final_reports_clean/scts_scores.json  선택 — SCTS (behavior/impact 모두 있을 때만 반영)
  nis_compliance_report.json      선택 — NIS-SBOM 적합성 실측

출력 (dashboard/public/data/):
  sbom.json                       항상 — SBOM 탐색기 실데이터
  summary.json                    --summary 시 — 실측 가능한 필드만 갱신, 나머지(추이 등)는 기존 값 유지
  findings.json                   --findings 시 — stage4/CVE 실측 진단으로 교체
  workspaces.json                 --workspaces 시 — experiments/workspaces/*/summary.json 집계 (일반화 실험 6종)

사용:
  python scripts/export_dashboard.py            # sbom.json만
  python scripts/export_dashboard.py --summary  # summary.json 부분 갱신 포함
  # unknown 주입(D2) 테스트 결과를 대시보드로:
  python scripts/export_dashboard.py --summary --findings \
      --stage4 output/_audit/d2_stage4_overlay.json \
      --impact-file output/stage5_impact_with_unknown.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "output"
DATA_DIR = PROJECT_ROOT / "dashboard" / "public" / "data"
WORKSPACES_DIR = PROJECT_ROOT / "experiments" / "workspaces"

# 일반화 실험 워크스페이스 표시명 (id → 제품형 이름)
WS_DISPLAY = {
    "picar": "PiCar-B Attack Demo",
    "nav2": "Nav2 Navigation Stack",
    "linorobot2": "Linorobot2",
    "ros2_control_demos": "ros2_control Demos",
    "smart_diffbot": "SMART DiffBot",
    "tortoisebot": "TortoiseBot",
    "turtlebot4": "TurtleBot4",
}

# 파이프라인 integrity_status → 대시보드 4버킷 (mismatched 는 변조로 별도 표시)
INTEGRITY_MAP = {
    "matched": "verified",
    "unverified": "unsigned",
    "no_baseline": "missing",
    "mismatched": "tampered",
}


def load_json(path: Path, required: bool = False):
    if not path.exists():
        if required:
            sys.exit(f"[export_dashboard] 필수 입력이 없습니다: {path}")
        return None
    with open(path) as f:
        return json.load(f)


def collect_licenses(src_dir: Path) -> dict[str, str]:
    """워크스페이스 package.xml에서 패키지명→라이선스 수집.

    stage2 산출물에 라이선스가 아직 없어서 원본에서 직접 보완한다.
    (파이프라인이 라이선스를 내보내기 시작하면 이 함수는 제거)
    """
    licenses: dict[str, str] = {}
    if not src_dir.is_dir():
        return licenses
    for pkg_xml in src_dir.rglob("package.xml"):
        try:
            root = ET.parse(pkg_xml).getroot()
            name = root.findtext("name")
            lic = [el.text.strip() for el in root.findall("license") if el.text]
            if name and lic:
                licenses[name] = " / ".join(lic)
        except ET.ParseError:
            continue
    return licenses


def strip_ws_prefix(path: str, ws_root: str) -> str:
    for prefix in (ws_root + "/", str(Path(ws_root).parent) + "/"):
        if path.startswith(prefix):
            return path[len(prefix):]
    return path


def build_sbom(stage2: dict, cve: dict | None, licenses: dict[str, str]) -> list[dict]:
    vulnerable = set()
    for m in (cve or {}).get("matches", []):
        name = m.get("package") or m.get("package_name") or m.get("name")
        if name:
            vulnerable.add(name)

    ws_root = str(Path(stage2.get("install_dir", "")).parent) or "~/ros2_ws"
    rows = []
    for p in stage2["packages"]:
        rs = p.get("runtime_surface") or {}
        # 일부 패키지는 워크스페이스 전역 surface를 공유하므로(수집 한계)
        # 자기 패키지 경로 아래의 아티팩트만 신뢰한다
        links = [
            strip_ws_prefix(x, ws_root)
            for x in (rs.get("executables") or []) + (rs.get("libraries") or [])
            if f"/{p['name']}/" in x
        ][:6]
        integrity = INTEGRITY_MAP.get(
            (p.get("security_status") or {}).get("integrity_status", ""), "unsigned"
        )
        row = {
            "name": p["name"],
            "version": p.get("version") or "0.0.0",
            "ecosystem": p.get("ecosystem") or "unknown",
            "purl": p.get("purl") or f"pkg:generic/{p['name']}",
            "license": licenses.get(p["name"], "—"),
            "integrity": integrity,
            "links": links,
        }
        if p["name"] in vulnerable:
            row["vulnerable"] = True
        rows.append(row)
    rows.sort(key=lambda r: r["name"])
    return rows


SEVERITY_KEY = {"critical": "crit", "high": "high", "medium": "med", "low": "low"}


def _loc(text: str) -> dict:
    """실측 산출물 텍스트는 영문 단일 — 양 언어에 동일 노출."""
    return {"en": text, "ko": text}


_FOREIGN_ROOT = re.compile(r"(?:/[^\s:\"']+)?/ros2_sbom_project/")


def _strip_root(path: str) -> str:
    """절대경로 → 저장소 기준 상대경로.

    현재 체크아웃 위치뿐 아니라 다른 PC 에서 만든 산출물의 저장소 경로(…/ros2_sbom_project/)도 잘라낸다.
    (근거 파일 경로는 실험한 VM 의 절대경로라, 저장소를 다른 위치에 받으면 그대로 남는 문제가 있었다)
    """
    return _FOREIGN_ROOT.sub("", path.replace(str(PROJECT_ROOT) + "/", ""))


def build_findings(stage4: dict | None, cve: dict | None, impact: dict | None) -> dict:
    """stage4 행동 기반 finding + CVE 매칭 → 대시보드 FindingsData 계약.

    D2 overlay 산출물(output/_audit/d2_stage4_overlay.json)도 동일 스키마라 그대로 지원.
    """
    config_rows = []
    for i, f in enumerate((stage4 or {}).get("findings") or [], start=1):
        sev = SEVERITY_KEY.get(str(f.get("severity", "")).lower(), "med")
        finding_id = str(f.get("finding_id", "finding")).replace("_", " ")
        confidence = f.get("confidence", 0)
        files = [_strip_root(str(p)) for p in f.get("affected_files") or []]
        config_rows.append({
            "severity": sev,
            "id": f"S4-{i:03d}",
            "pkg": f.get("package_name", "unknown"),
            "confidence": round(confidence * 100) if confidence <= 1 else round(confidence),
            "status": {"cls": sev, "label": _loc(finding_id)},
            "file": _loc(files[0] if files else "—"),
            "title": _loc(f"{f.get('package_name', '')}: {finding_id}"),
            "desc": _loc(f.get("description", "")),
        })

    cve_rows = []
    for i, m in enumerate((cve or {}).get("matches") or [], start=1):
        sev = SEVERITY_KEY.get(str(m.get("severity", "")).lower(), "med")
        cve_id = m.get("cve_id") or m.get("id") or ""
        fixed = m.get("fixed_version") or ""
        cve_rows.append({
            "severity": sev,
            "id": f"CVE-{i:03d}",
            "pkg": f"{m.get('package') or m.get('package_name', '')} {m.get('version', '')}".strip(),
            "confidence": 100,
            "status": {"cls": sev, "label": _loc(cve_id)},
            "file": _loc(m.get("purl", "—")),
            "title": _loc(f"{m.get('package') or m.get('package_name', '')}: {cve_id}"),
            "desc": _loc(m.get("summary") or m.get("description", "")),
            "cve": cve_id,
            "cvss": str(m.get("cvss_score") or m.get("cvss") or ""),
            "fix": _loc(f"Fixed in {fixed}" if fixed else "—"),
        })

    pc = (impact or {}).get("package_classification") or {}
    triage = {
        "reachable": pc.get("reachable_packages", 0),
        "verifiedNotReachable": pc.get("unreachable_packages", 0),
        "needsEvidence": pc.get("unknown_packages", 0),
    }
    return {"cve": cve_rows, "config": config_rows, "triage": triage}


_SEVERITY_ORDER = {"crit": 0, "high": 1, "med": 2, "low": 3}


def build_actions(findings: dict) -> list[dict]:
    """실측 finding → Action Center 카드 (심각도 높은 순 최대 3건).

    CVE finding은 버전 업그레이드, 행동 기반 finding은 격리·출처 증빙 액션으로 변환.
    """
    rows = sorted(
        findings["cve"] + findings["config"],
        key=lambda r: (_SEVERITY_ORDER[r["severity"]], -r["confidence"]),
    )
    actions = []
    # 같은 패키지에 행동 기반 finding 이 여럿이면 카드 제목이 똑같아지므로 finding 종류를 붙인다
    pkg_count: dict[str, int] = {}
    for r in rows[:3]:
        pkg_count[r["pkg"].split(" ")[0]] = pkg_count.get(r["pkg"].split(" ")[0], 0) + 1
    for row in rows[:3]:
        pkg = row["pkg"].split(" ")[0]
        if row.get("cve"):
            fix = row.get("fix", {}).get("en", "")
            title = {"en": f"Upgrade {row['pkg']}", "ko": f"{row['pkg']} 업그레이드"}
            desc = _loc(f"{row['cve']}: {row['desc']['en'][:120]}")
            effect = _loc(fix if fix != "—" else row["cve"])
        else:
            title = {
                "en": f"Quarantine {pkg} & verify provenance",
                "ko": f"{pkg} 격리 및 출처 증빙 확인",
            }
            if pkg_count[pkg] > 1:
                lab = row["status"]["label"]
                title = {"en": f"{title['en']} · {lab['en']}", "ko": f"{title['ko']} · {lab['ko']}"}
            desc = {
                "en": f"Behavior-based detection ({row['status']['label']['en']}, confidence {row['confidence']}%). Verify the package origin or remove it from the workspace.",
                "ko": f"행동 기반 탐지({row['status']['label']['en']}, 신뢰도 {row['confidence']}%). 패키지 출처를 증빙하거나 워크스페이스에서 제거하세요.",
            }
            effect = {"en": "Open findings −1", "ko": "미해결 진단 −1"}
        actions.append({
            "severity": row["severity"],
            "title": title,
            "desc": desc,
            "effect": effect,
            "effect2": _loc(f"{row['severity'].upper()} · {row['id']}"),
            "to": "/findings",
        })
    return actions


def load_critical_interfaces(config_path: Path) -> list[str]:
    """config/critical_interfaces.yaml에서 인터페이스 이름 목록 (weight 내림차순).

    PyYAML 의존을 피하기 위해 라인 파싱 — 이 파일의 구조(name/weight 필드)에만 의존한다.
    """
    if not config_path.exists():
        return []
    entries: list[tuple[float, str]] = []
    name, weight = None, 0.0
    for line in config_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("- name:"):
            if name:
                entries.append((weight, name))
            name, weight = stripped.split(":", 1)[1].strip(), 0.0
        elif stripped.startswith("weight:") and name:
            try:
                weight = float(stripped.split(":", 1)[1].strip())
            except ValueError:
                pass
    if name:
        entries.append((weight, name))
    return [n for _, n in sorted(entries, key=lambda e: -e[0])]


def append_scan_history(summary: dict, history_path: Path) -> tuple[int, dict]:
    """스캔 이력에 이번 스냅샷을 추가하고 (scanId, trend 시리즈)를 반환한다."""
    history = load_json(history_path) or []
    history.append({
        "at": summary["scan"]["scannedAt"],
        "openFindings": summary["kpi"]["openFindings"],
        "criticalFindings": summary["kpi"]["criticalFindings"],
        "packages": summary["kpi"]["packages"],
        "components": summary["kpi"]["components"],
        "scts": summary["trust"]["scts"],
        "behavior": summary["trust"]["behavior"],
        "impact": summary["trust"]["impact"],
    })
    with open(history_path, "w") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)
        f.write("\n")

    recent = history[-12:]
    trend = {
        "labels": [e["at"][5:10] for e in recent],  # MM-DD
        "openFindings": [e["openFindings"] for e in recent],
        "criticalFindings": [e["criticalFindings"] for e in recent],
        "scts": [e["scts"] for e in recent],
        "behavior": [e["behavior"] for e in recent],
        "impact": [e["impact"] for e in recent],
    }
    return len(history), trend


def aggregate_runtime_surface(stage2: dict) -> dict:
    """워크스페이스 전체 runtime surface — 패키지 간 중복(전역 오염) 제거를 위해
    고유 경로 기준으로 집계한다."""
    key_map = {
        "executables": "executables",
        "libraries": "libraries",
        "launch_files": "launchFiles",
        "plugin_libraries": "pluginLibs",
        "message_interfaces": "msgInterfaces",
    }
    unique: dict[str, set] = {dst: set() for dst in key_map.values()}
    for p in stage2["packages"]:
        rs = p.get("runtime_surface") or {}
        for src, dst in key_map.items():
            unique[dst].update(map(str, rs.get(src) or []))
    return {dst: len(paths) for dst, paths in unique.items()}


def count_components(stage2: dict) -> tuple[int, dict]:
    """워크스페이스 패키지 + 해소된 의존성(고유 purl) = 분석된 구성요소 수.

    생태계 분포는 의존성 해소 결과 기준 (SBOM의 실제 공급망 구성).
    """
    seen: dict[str, str] = {}  # purl → ecosystem
    for p in stage2["packages"]:
        seen[p.get("purl") or p["name"]] = p.get("ecosystem") or "unknown"
        for dep in (p.get("resolved") or {}).values():
            if not isinstance(dep, dict):
                continue
            for rp in dep.get("resolved_packages") or []:
                if isinstance(rp, dict):
                    seen[rp.get("purl") or rp["name"]] = rp.get("ecosystem") or "unknown"
    eco = {"ros": 0, "apt": 0, "pip": 0, "unknown": 0}
    for e in seen.values():
        eco[e if e in eco else "unknown"] += 1
    return len(seen), eco


def update_summary(
    stage2: dict,
    impact: dict | None,
    scts: dict | None,
    findings: dict | None = None,
    *,
    path: Path | None = None,
    template: Path | None = None,
    history_path: Path | None = None,
    workspace_name: str | None = None,
) -> list[str]:
    """summary.json의 실측 가능 필드만 갱신. 갱신한 필드 목록을 반환.

    path: 갱신·저장할 summary.json (기본 DATA_DIR/summary.json)
    template: path 가 없을 때 복제해 시작할 원본 (워크스페이스별 export 용)
    history_path: 스캔 이력 (기본 OUTPUT_DIR/scan_history.json)
    """
    path = path or DATA_DIR / "summary.json"
    if not path.exists() and template is not None:
        summary = load_json(template, required=True)
    else:
        summary = load_json(path, required=True)
    updated: list[str] = []
    if workspace_name:
        summary["scan"]["workspace"] = workspace_name
        updated.append("scan.workspace")

    n_pkgs = stage2["package_count"]
    n_comps, eco = count_components(stage2)

    summary["scan"]["workspacePath"] = "~/" + Path(stage2["install_dir"]).parent.name
    summary["scan"]["scannedAt"] = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    updated.append("scan.workspacePath/scannedAt")

    if impact:
        gs = impact.get("graph_summary") or {}
        if gs.get("node_count"):
            summary["scan"]["graphNodes"] = gs["node_count"]
            summary["scan"]["graphEdges"] = gs.get("edge_count", 0)
            updated.append("scan.graphNodes/Edges")

    summary["kpi"]["packages"] = n_pkgs
    summary["kpi"]["components"] = n_comps
    updated.append("kpi.packages/components")

    summary["ecosystems"] = eco
    updated.append("ecosystems")

    summary["runtimeSurface"] = aggregate_runtime_surface(stage2)
    updated.append("runtimeSurface")

    # 증거 커버리지: finding→파일 매핑 비율 (stage5 impact 실측)
    coverage = (impact or {}).get("coverage") or {}
    if coverage:
        total_f = coverage.get("total_findings", 0)
        summary["scan"]["evidenceCoverage"] = (
            round(coverage.get("findings_mapped_to_file", 0) / total_f, 3) if total_f else 1.0
        )
        updated.append("scan.evidenceCoverage")

    # 핵심 인터페이스 목록: Stage 5 critical config 실측
    interfaces = load_critical_interfaces(PROJECT_ROOT / "config" / "critical_interfaces.yaml")
    if interfaces:
        summary["reachability"]["interfaces"] = interfaces[:8]
        updated.append("reachability.interfaces")

    # --findings 시 진단 계열도 실측으로 (심각도·집중 패키지·KPI·도달성)
    if findings is not None:
        all_rows = findings["cve"] + findings["config"]
        sev_full = {"crit": "critical", "high": "high", "med": "medium", "low": "low"}
        severity = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        per_pkg: dict[str, int] = {}
        for row in all_rows:
            severity[sev_full[row["severity"]]] += 1
            pkg_name = row["pkg"].split(" ")[0]
            per_pkg[pkg_name] = per_pkg.get(pkg_name, 0) + 1
        summary["severity"] = severity
        summary["topAffected"] = [
            {"name": name, "findings": count}
            for name, count in sorted(per_pkg.items(), key=lambda kv: -kv[1])[:4]
        ]
        summary["kpi"]["openFindings"] = len(all_rows)
        summary["kpi"]["criticalFindings"] = severity["critical"]
        summary["kpi"]["findingsSpark"] = [len(all_rows)] * 12
        summary["reachability"].update(
            {
                "reachable": findings["triage"]["reachable"],
                "verifiedNotReachable": findings["triage"]["verifiedNotReachable"],
                "evidenceMissing": findings["triage"]["needsEvidence"],
            }
        )
        summary["actions"] = build_actions(findings)
        updated.append("severity/topAffected/kpi.findings/reachability/actions")

    # SCTS 실측 반영. 진단 0건이면 impact_trust 가 null (partial) —
    # 도달 가능 경로 없음 → impact_score 0 → impact_trust 1.0 으로 간주 (render_pdf_reports 와 동일 규칙)
    if scts and scts.get("behavior_trust") is not None:
        bw, iw = scts.get("behavior_weight", 0.4), scts.get("impact_weight", 0.6)
        bt = scts["behavior_trust"]
        it = scts["impact_trust"] if scts.get("impact_trust") is not None else 1.0
        summary["trust"].update(
            {
                "scts": scts["final_scts"] if scts.get("final_scts") is not None else round(bw * bt + iw * it, 4),
                "behavior": bt,
                "impact": it,
                "behaviorWeight": scts.get("behavior_weight", 0.4),
                "impactWeight": scts.get("impact_weight", 0.6),
            }
        )
        updated.append("trust")

    # 스캔 이력 → scanId·추이·스파크라인·SCTS delta
    # (trust 갱신 뒤에 실행해야 이력·delta가 최종 실측값을 기록한다)
    prev_scts = None
    history_path = history_path or OUTPUT_DIR / "scan_history.json"
    prev_history = load_json(history_path) or []
    if prev_history:
        prev_scts = prev_history[-1].get("scts")
    scan_id, trend = append_scan_history(summary, history_path)
    recent = (load_json(history_path) or [])[-12:]
    summary["scan"]["scanId"] = scan_id
    summary["trend"] = trend
    summary["kpi"]["packagesSpark"] = [h["packages"] for h in recent]
    summary["kpi"]["componentsSpark"] = [h["components"] for h in recent]
    summary["kpi"]["findingsSpark"] = trend["openFindings"]
    # 첫 스캔은 비교 대상이 없으므로 delta 0 (목데이터 delta 잔재 제거)
    summary["trust"]["delta"] = (
        round(summary["trust"]["scts"] - prev_scts, 2) if prev_scts is not None else 0.0
    )
    updated.append("scan.scanId/trend/sparks/trust.delta")

    # 정합성 검사: im1(도달성 판정 완료 핵심 인터페이스)의 분모는
    # 등록된 핵심 인터페이스 수(reachability.interfaces)와 일치해야 한다.
    n_ifaces = len(summary.get("reachability", {}).get("interfaces", []))
    for m in summary.get("sctsEvidence", {}).get("impact", []):
        if m.get("labelKey") != "im1":
            continue
        denom = str(m.get("value", "")).split("/")[-1].strip()
        if denom.isdigit() and int(denom) != n_ifaces:
            print(f"[경고] sctsEvidence.im1 분모({denom}) ≠ 핵심 인터페이스 수({n_ifaces}) "
                  f"— summary.json의 두 값을 같은 기준으로 맞추세요")

    with open(path, "w") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return updated


def build_workspaces() -> list[dict]:
    """experiments/workspaces/*/summary.json(일반화 실험 산출물) → 대시보드 플릿 요약."""
    rows = []
    for path in sorted(WORKSPACES_DIR.glob("*/summary.json")):
        d = load_json(path)
        if not d:
            continue
        ws_id = d.get("workspace") or path.parent.name
        s12 = d.get("stage1_2") or {}
        s3 = d.get("stage3_sbom") or {}
        s4 = d.get("stage4_findings") or {}
        s5 = d.get("stage5_impact") or {}
        gs = s5.get("graph_summary") or {}
        pc = s5.get("package_classification") or {}
        rows.append({
            "id": ws_id,
            "name": WS_DISPLAY.get(ws_id, ws_id),
            "exportedAt": d.get("exported_at"),
            "gitCommit": d.get("git_commit"),
            "packages": s12.get("packages", 0),
            "components": s3.get("components", s12.get("packages", 0)),
            "ecosystems": s12.get("ecosystems") or {},
            "findings": s4.get("total", 0),
            "findingsBySeverity": s4.get("by_severity") or {},
            "findingsDetail": s4.get("detail") or [],
            "nisScore": (d.get("nis") or {}).get("score_pct"),
            "graphNodes": gs.get("node_count", 0),
            "graphEdges": gs.get("edge_count", 0),
            "reachable": pc.get("reachable_packages", 0),
            "hasDetail": (DATA_DIR / "ws" / ws_id / "summary.json").exists(),
            "productName": _ws_meta(ws_id).get("product_name", WS_DISPLAY.get(ws_id, ws_id)),
        })
    # 상세 데이터 있는 것 먼저, 그 안에서 패키지 수 내림차순 — 대표 워크스페이스(Nav2)가 위로
    rows.sort(key=lambda r: (not r["hasDetail"], -r["packages"]))
    return rows


def merge_workspace_rows(existing_path: Path, fresh: list[dict], exported: list[str]) -> list[dict]:
    """--ws export 는 방금 export 한 워크스페이스 행만 갱신하고 나머지 행은 기존 workspaces.json 그대로 둔다.

    build_workspaces() 는 experiments/workspaces/*/summary.json 을 다시 읽는데, 그 요약이 화면 상세 데이터
    (data/ws/<id>/)보다 오래된 워크스페이스가 있다(예: nav2 진단 6 → 4). 시연 스크립트(demo/analyze.sh)가
    --ws picar 를 돌릴 때마다 다른 워크스페이스의 목록 숫자와 이름이 되돌아가지 않게 한다.
    기존 파일이 없거나 읽을 수 없으면 fresh 를 그대로 쓴다.
    """
    existing = load_json(existing_path)
    if not isinstance(existing, list) or not existing:
        return fresh
    fresh_by_id = {r["id"]: r for r in fresh}
    rows = []
    seen = set()
    for r in existing:
        rid = r.get("id")
        seen.add(rid)
        rows.append(fresh_by_id[rid] if rid in exported and rid in fresh_by_id else r)
    rows += [fresh_by_id[w] for w in exported if w in fresh_by_id and w not in seen]
    for r in rows:   # 상세 데이터 존재 여부는 실제 파일 기준으로 다시 맞춘다
        r["hasDetail"] = (DATA_DIR / "ws" / r["id"] / "summary.json").exists()
    rows.sort(key=lambda r: (not r["hasDetail"], -r["packages"]))
    return rows


def _ws_meta(ws_id: str) -> dict:
    """run_workspace_pipeline.py 가 남긴 output/<id>/workspace_meta.json."""
    return load_json(OUTPUT_DIR / ws_id / "workspace_meta.json") or {}


def export_workspace(ws_id: str, *, pdf: bool = False, template_summary: Path | None = None) -> bool:
    """output/<ws_id>/ 파이프라인 산출물 → dashboard/public/data/ws/<ws_id>/ + public/reports/<ws_id>/."""
    src = OUTPUT_DIR / ws_id
    stage2_path = src / "stage2_metadata.enriched.json"
    if not stage2_path.exists():
        stage2_path = src / "stage2_metadata.json"
    if not stage2_path.exists():
        print(f"[ws:{ws_id}] stage2 산출물 없음 — 건너뜀 ({src})")
        return False
    meta = _ws_meta(ws_id)
    name = meta.get("product_name", WS_DISPLAY.get(ws_id, ws_id))
    data_dir = DATA_DIR / "ws" / ws_id
    data_dir.mkdir(parents=True, exist_ok=True)

    stage2 = load_json(stage2_path, required=True)
    cve = load_json(src / "cve_findings.json")
    impact = load_json(src / "stage5_impact.json")
    scts = load_json(src / "scts_scores.json")
    stage4 = load_json(src / "stage4_findings.json")

    findings_data = build_findings(stage4, cve, impact)
    (data_dir / "findings.json").write_text(json.dumps(findings_data, ensure_ascii=False, indent=2) + "\n")

    licenses = collect_licenses(Path(stage2.get("workspace", "")))
    sbom = build_sbom(stage2, cve, licenses)
    (data_dir / "sbom.json").write_text(json.dumps(sbom, ensure_ascii=False, indent=2) + "\n")

    for candidate in ("ros2_sbom.nis.cdx.json", "ros2_sbom.enriched.cdx.json", "ros2_sbom.cdx.json"):
        if (src / candidate).exists():
            (data_dir / "sbom.cdx.json").write_bytes((src / candidate).read_bytes())
            break
    if (src / "nis_compliance_report.json").exists():
        (data_dir / "nis.json").write_bytes((src / "nis_compliance_report.json").read_bytes())

    # impact.json: 아직 그래프 뷰 계약 변환기가 없으므로 루트 데모 그래프를 복제 (TODO: stage5 → 그래프 뷰 변환)
    if not (data_dir / "impact.json").exists() and (DATA_DIR / "impact.json").exists():
        (data_dir / "impact.json").write_bytes((DATA_DIR / "impact.json").read_bytes())

    updated = update_summary(
        stage2, impact, scts, findings=findings_data,
        path=data_dir / "summary.json",
        template=template_summary or DATA_DIR / "summary.json",
        history_path=src / "scan_history.json",
        workspace_name=name,
    )
    n_f = len(findings_data["cve"]) + len(findings_data["config"])
    print(f"[ws:{ws_id}] {name}: 패키지 {len(sbom)} · 진단 {n_f} · summary {len(updated)}필드 → {data_dir.relative_to(PROJECT_ROOT)}")

    if pdf:
        import subprocess
        pdf_dir = DATA_DIR.parent / "reports" / ws_id
        cmd = [sys.executable, str(PROJECT_ROOT / "scripts" / "render_pdf_reports.py"),
               "--source-dir", str(src), "--out", str(pdf_dir)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(f"[ws:{ws_id}] PDF 렌더링 실패: {r.stderr.strip()[-600:]}")
        else:
            (data_dir / "reports.json").write_bytes((pdf_dir / "index.json").read_bytes())
            print(f"[ws:{ws_id}] PDF {len(load_json(pdf_dir / 'index.json')['reports'])}종 → public/reports/{ws_id}/")
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--summary", action="store_true", help="summary.json의 실측 필드도 갱신")
    ap.add_argument("--workspaces", action="store_true",
                    help="experiments/workspaces 요약을 workspaces.json으로 집계")
    ap.add_argument("--findings", action="store_true",
                    help="findings.json을 stage4/CVE 실측 진단으로 교체 (+--summary 시 심각도·도달성 갱신)")
    ap.add_argument("--stage4", type=Path, default=None,
                    help="stage4 findings 경로 (기본 output/stage4_findings.json, D2는 output/_audit/d2_stage4_overlay.json)")
    ap.add_argument("--impact-file", type=Path, default=None,
                    help="stage5 impact 경로 재정의 (unknown 주입 테스트는 output/stage5_impact_with_unknown.json)")
    ap.add_argument("--scts-file", type=Path, default=None,
                    help="SCTS scores 경로 재정의 (unknown 주입 테스트는 output/final_reports_with_unknown/scts_scores.json)")
    ap.add_argument("--output-dir", type=Path, default=DATA_DIR)
    ap.add_argument("--all-workspaces", action="store_true",
                    help="output/<id>/workspace_meta.json 이 있는 모든 워크스페이스를 data/ws/<id>/ 로 export (+ --pdf 시 PDF)")
    ap.add_argument("--ws", action="append", default=[], help="특정 워크스페이스 id만 export (반복 가능)")
    ap.add_argument("--pdf", action="store_true",
                    help="scripts/render_pdf_reports.py로 PDF 2종을 dashboard/public/reports/에 렌더링하고 data/reports.json 매니페스트 생성")
    args = ap.parse_args()

    # ── 워크스페이스별 export (신규 레이아웃) ──
    ws_ids = list(args.ws)
    if args.all_workspaces:
        ws_ids += sorted(p.parent.name for p in OUTPUT_DIR.glob("*/workspace_meta.json") if p.parent.name not in ws_ids)
    if ws_ids:
        done = [w for w in ws_ids if export_workspace(w, pdf=args.pdf)]
        ws_rows = merge_workspace_rows(args.output_dir / "workspaces.json", build_workspaces(), done)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        with open(args.output_dir / "workspaces.json", "w") as f:
            json.dump(ws_rows, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(f"[workspaces.json] {len(ws_rows)}개 (상세 {sum(1 for r in ws_rows if r['hasDetail'])}개) — export {done}")
        if not args.summary and not args.findings and not args.workspaces and not args.pdf:
            print("완료 — dashboard/public/data/ws/ 갱신됨")
            return
        if not (OUTPUT_DIR / "stage2_metadata.enriched.json").exists():
            print("완료 — 루트(레거시) export 는 output/stage2_metadata.enriched.json 이 없어 생략")
            return

    stage2 = load_json(OUTPUT_DIR / "stage2_metadata.enriched.json", required=True)
    cve = load_json(OUTPUT_DIR / "cve_findings.json")
    impact = load_json(args.impact_file or OUTPUT_DIR / "stage5_impact.json")
    scts = load_json(args.scts_file or OUTPUT_DIR / "final_reports_clean" / "scts_scores.json")

    findings_data = None
    if args.findings:
        stage4 = load_json(args.stage4 or OUTPUT_DIR / "stage4_findings.json")
        findings_data = build_findings(stage4, cve, impact)
        with open(args.output_dir / "findings.json", "w") as f:
            json.dump(findings_data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(f"[findings.json] 실측 진단 — CVE {len(findings_data['cve'])}건, "
              f"행동 기반 {len(findings_data['config'])}건, triage {findings_data['triage']}")

    src_dir = Path(stage2.get("workspace", ""))
    licenses = collect_licenses(src_dir)

    sbom = build_sbom(stage2, cve, licenses)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with open(args.output_dir / "sbom.json", "w") as f:
        json.dump(sbom, f, ensure_ascii=False, indent=2)
        f.write("\n")

    # 파이프라인 CycloneDX 문서를 대시보드 다운로드용으로 동기화
    # NIS 기본항목 주입본(run_stage3/run_nis_compliance 산출)이 있으면 우선
    cdx_src = None
    for candidate in ("ros2_sbom.nis.cdx.json", "ros2_sbom.enriched.cdx.json"):
        if (OUTPUT_DIR / candidate).exists():
            cdx_src = OUTPUT_DIR / candidate
            break
    if cdx_src is not None:
        (args.output_dir / "sbom.cdx.json").write_bytes(cdx_src.read_bytes())
        print(f"[sbom.cdx.json] CycloneDX 문서 동기화 ({cdx_src.name})")

    # 국정원 NIS-SBOM 적합성 실측 리포트 → 대시보드 NIS 뷰 데이터
    nis_src = OUTPUT_DIR / "nis_compliance_report.json"
    if nis_src.exists():
        (args.output_dir / "nis.json").write_bytes(nis_src.read_bytes())
        print("[nis.json] NIS-SBOM 적합성 리포트 동기화")
    n_vuln = sum(1 for r in sbom if r.get("vulnerable"))
    n_lic = sum(1 for r in sbom if r["license"] != "—")
    print(f"[sbom.json] {len(sbom)}개 패키지 (라이선스 {n_lic}, CVE 매칭 {n_vuln})")

    if args.summary:
        updated = update_summary(stage2, impact, scts, findings=findings_data)
        print(f"[summary.json] 실측 갱신: {', '.join(updated)}")
        mocks = ["sctsEvidence(산출 근거 표)"]
        if findings_data is None:
            mocks = ["severity", "topAffected", "reachability", "Action Center"] + mocks
        if "trust" not in updated:
            mocks.append("trust(SCTS impact 미산출 — --scts-file 지정 검토)")
        print(f"[summary.json] 목데이터 유지: {', '.join(mocks)}")
    if args.workspaces:
        ws_rows = build_workspaces()
        with open(args.output_dir / "workspaces.json", "w") as f:
            json.dump(ws_rows, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(f"[workspaces.json] 일반화 실험 {len(ws_rows)}개 워크스페이스 집계")
    if args.pdf:
        import subprocess
        pdf_dir = args.output_dir.parent / "reports"
        cmd = [sys.executable, str(PROJECT_ROOT / "scripts" / "render_pdf_reports.py"), "--out", str(pdf_dir)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(f"[reports] PDF 렌더링 실패:\n{r.stderr.strip()[-800:]}")
        else:
            (args.output_dir / "reports.json").write_bytes((pdf_dir / "index.json").read_bytes())
            for line in r.stdout.strip().splitlines():
                if line.startswith("wrote") and line.endswith(")"):
                    print("[reports]", line.split("/")[-1])
            print("[reports.json] PDF 매니페스트 동기화")
    print("완료 — dashboard/public/data/ 갱신됨")


if __name__ == "__main__":
    main()
