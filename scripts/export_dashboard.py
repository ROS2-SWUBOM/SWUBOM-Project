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
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "output"
DATA_DIR = PROJECT_ROOT / "dashboard" / "public" / "data"

# 파이프라인 integrity_status → 대시보드 3버킷
INTEGRITY_MAP = {
    "matched": "verified",
    "unverified": "unsigned",
    "no_baseline": "missing",
    "mismatched": "missing",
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


def _strip_root(path: str) -> str:
    return path.replace(str(PROJECT_ROOT) + "/", "")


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
            "title": _loc(f"{f.get('package_name', '')} — {finding_id}"),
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
            "title": _loc(f"{m.get('package') or m.get('package_name', '')} — {cve_id}"),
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
) -> list[str]:
    """summary.json의 실측 가능 필드만 갱신. 갱신한 필드 목록을 반환."""
    path = DATA_DIR / "summary.json"
    summary = load_json(path, required=True)
    updated: list[str] = []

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
    # 스캔 이력이 아직 없으므로 스파크라인은 현재값 평평한 시리즈 (목 추이와 혼용 방지)
    summary["kpi"]["packagesSpark"] = [n_pkgs] * 12
    summary["kpi"]["componentsSpark"] = [n_comps] * 12
    updated.append("kpi.packages/components(+spark)")

    summary["ecosystems"] = eco
    updated.append("ecosystems")

    summary["runtimeSurface"] = aggregate_runtime_surface(stage2)
    updated.append("runtimeSurface")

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
        updated.append("severity/topAffected/kpi.findings/reachability")

    # SCTS는 behavior/impact 둘 다 산출됐을 때만 반영 (partial이면 목데이터 유지)
    if scts and scts.get("behavior_trust") is not None and scts.get("impact_trust") is not None:
        summary["trust"].update(
            {
                "scts": scts["final_scts"],
                "behavior": scts["behavior_trust"],
                "impact": scts["impact_trust"],
                "behaviorWeight": scts.get("behavior_weight", 0.4),
                "impactWeight": scts.get("impact_weight", 0.6),
            }
        )
        updated.append("trust")

    with open(path, "w") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return updated


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--summary", action="store_true", help="summary.json의 실측 필드도 갱신")
    ap.add_argument("--findings", action="store_true",
                    help="findings.json을 stage4/CVE 실측 진단으로 교체 (+--summary 시 심각도·도달성 갱신)")
    ap.add_argument("--stage4", type=Path, default=None,
                    help="stage4 findings 경로 (기본 output/stage4_findings.json, D2는 output/_audit/d2_stage4_overlay.json)")
    ap.add_argument("--impact-file", type=Path, default=None,
                    help="stage5 impact 경로 재정의 (unknown 주입 테스트는 output/stage5_impact_with_unknown.json)")
    ap.add_argument("--output-dir", type=Path, default=DATA_DIR)
    args = ap.parse_args()

    stage2 = load_json(OUTPUT_DIR / "stage2_metadata.enriched.json", required=True)
    cve = load_json(OUTPUT_DIR / "cve_findings.json")
    impact = load_json(args.impact_file or OUTPUT_DIR / "stage5_impact.json")
    scts = load_json(OUTPUT_DIR / "final_reports_clean" / "scts_scores.json")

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
        mocks = ["scanId", "evidenceCoverage", "trend", "sctsEvidence", "Action Center(i18n)"]
        if findings_data is None:
            mocks = ["severity", "topAffected", "reachability"] + mocks
        if "trust" not in updated:
            mocks.append("trust(SCTS impact 미산출)")
        print(f"[summary.json] 목데이터 유지: {', '.join(mocks)}")
    print("완료 — dashboard/public/data/ 갱신됨")


if __name__ == "__main__":
    main()
