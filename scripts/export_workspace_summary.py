#!/usr/bin/env python3
"""워크스페이스별 파이프라인 결과 요약을 experiments/workspaces/ 아래에 기록한다.

output/ 은 .gitignore 대상이라 팀원 간 결과 교차 확인이 불가능하다.
이 스크립트는 대용량 원본 대신 지표와 finding 목록만 뽑아 커밋 가능한
형태로 저장한다.

사용법:
    python3 scripts/export_workspace_summary.py --name nav2
    python3 scripts/export_workspace_summary.py --name linorobot2 \
        --output-dir output/linorobot2
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--name", required=True, help="워크스페이스 이름 (예: nav2)")
    ap.add_argument("--output-dir", default=str(ROOT / "output"),
                    help="파이프라인 산출물 디렉토리")
    ap.add_argument("--dest", default=None,
                    help="요약 저장 위치 (기본: experiments/workspaces/<name>/summary.json)")
    args = ap.parse_args()

    out = Path(args.output_dir).expanduser()
    dest = Path(args.dest) if args.dest else ROOT / "experiments" / "workspaces" / args.name / "summary.json"

    s2 = load(out / "stage2_metadata.json")
    s4 = load(out / "stage4_findings.json")
    s5 = load(out / "stage5_impact.json")
    nis = load(out / "nis_compliance_report.json")
    sbom = load(out / "ros2_sbom.enriched.cdx.json")

    if s2 is None:
        print(f"[ERROR] stage2_metadata.json not found in {out}")
        return 1

    pkgs = s2.get("packages", [])
    summary = {
        "workspace": args.name,
        "exported_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "git_commit": git_head(),
        "source_dir": str(out),
        "stage1_2": {
            "packages": len(pkgs),
            "files_collected": sum(1 for p in pkgs if p.get("file_hashes")),
            "ecosystems": _count(pkgs, "ecosystem"),
            "dependency_ecosystems": _dep_ecosystems(pkgs),
        },
    }

    if sbom:
        comps = sbom.get("components", [])
        summary["stage3_sbom"] = {
            "components": len(comps),
            "with_purl": sum(1 for c in comps if c.get("purl")),
            "with_version": sum(1 for c in comps if c.get("version")),
            "dependencies": len(sbom.get("dependencies", [])),
        }

    if nis:
        summary["nis"] = nis.get("summary", nis)

    if s4:
        findings = s4.get("findings", [])
        summary["stage4_findings"] = {
            "total": len(findings),
            "by_id": _count(findings, "finding_id"),
            "by_severity": _count(findings, "severity"),
            "detail": [
                {"package": f.get("package_name"), "finding": f.get("finding_id"),
                 "severity": f.get("severity"), "confidence": f.get("confidence")}
                for f in findings
            ],
        }

    if s5:
        summary["stage5_impact"] = {
            "coverage": s5.get("coverage"),
            "graph_summary": s5.get("graph_summary"),
            "package_classification": s5.get("package_classification"),
        }

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    print(f"요약 저장: {dest}")
    print(f"  패키지 {summary['stage1_2']['packages']} / "
          f"파일수집 {summary['stage1_2']['files_collected']} / "
          f"finding {summary.get('stage4_findings', {}).get('total', '-')}")
    return 0


def _count(items, key):
    result = {}
    for it in items:
        v = str(it.get(key))
        result[v] = result.get(v, 0) + 1
    return result


def _dep_ecosystems(pkgs):
    result = {}
    for p in pkgs:
        for _, r in (p.get("resolved") or {}).items():
            if not isinstance(r, dict):
                continue
            for eco in ("apt", "pip", "ros", "unknown"):
                n = len(r.get(eco) or [])
                if n:
                    result[eco] = result.get(eco, 0) + n
    return result


if __name__ == "__main__":
    raise SystemExit(main())
