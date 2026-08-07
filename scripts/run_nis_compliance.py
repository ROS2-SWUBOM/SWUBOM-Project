#!/usr/bin/env python3
"""
scripts/run_nis_compliance.py

국정원 NIS-SBOM 기본항목 v1.0 (표 35) 적용 + 적합성 채점.

기존에 생성된 CycloneDX SBOM에 NIS 기본항목을 주입하고 항목별 적합성을
채점한다. run_stage3.py는 생성 시점에 같은 과정을 자동 수행하므로,
이 스크립트는 이미 만들어진 SBOM 파일을 사후 보강할 때 사용한다.

Input:
    output/ros2_sbom.enriched.cdx.json (없으면 ros2_sbom.cdx.json)
    output/stage2_metadata.json        (해시·경로·의존관계 소스)
    output/cve_findings.json           (선택 — 취약점 항목 채점 보조)

Output:
    output/ros2_sbom.nis.cdx.json      (NIS 항목 주입본)
    output/nis_compliance_report.json  (20개 항목 채점 리포트)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ros2_sbom.sbom.nis_enricher import NISEnricher
from ros2_sbom.sbom.nis_validator import NISValidator


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Apply NIS-SBOM basic fields (표 35) and score compliance."
    )
    parser.add_argument("--input", type=Path, default=None,
                        help="CycloneDX SBOM input (default: output/ros2_sbom.enriched.cdx.json)")
    parser.add_argument("--stage2", type=Path, default=ROOT / "output" / "stage2_metadata.json")
    parser.add_argument("--cve", type=Path, default=ROOT / "output" / "cve_findings.json")
    parser.add_argument("--output-bom", type=Path, default=ROOT / "output" / "ros2_sbom.nis.cdx.json")
    parser.add_argument("--report", type=Path, default=ROOT / "output" / "nis_compliance_report.json")
    parser.add_argument("--org", default="SWUBOM")
    parser.add_argument("--product-name", default="Nav2 Navigation Stack")
    parser.add_argument("--product-version", default="ROS 2 Humble")
    args = parser.parse_args(argv)

    input_path = args.input
    if input_path is None:
        for candidate in (
            ROOT / "output" / "ros2_sbom.enriched.cdx.json",
            ROOT / "output" / "ros2_sbom.cdx.json",
        ):
            if candidate.exists():
                input_path = candidate
                break
    if input_path is None or not input_path.exists():
        print("ERROR: no CycloneDX SBOM input found. Run scripts/run_stage3.py first.")
        return 1

    payload = json.loads(input_path.read_text(encoding="utf-8"))
    stage2 = json.loads(args.stage2.read_text(encoding="utf-8")) if args.stage2.exists() else {}
    cve_report = json.loads(args.cve.read_text(encoding="utf-8")) if args.cve.exists() else None

    enricher = NISEnricher(
        org=args.org,
        product_name=args.product_name,
        product_version=args.product_version,
        serial_file=args.output_bom.parent / ".nis_serial.json",
    )
    payload = enricher.enrich(
        payload, stage2_data=stage2, workspace_src=stage2.get("workspace")
    )

    report = NISValidator().validate(payload, cve_report=cve_report)

    args.output_bom.parent.mkdir(parents=True, exist_ok=True)
    args.output_bom.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    args.report.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    summary = report["summary"]
    print(f"Input SBOM : {input_path}")
    print(f"NIS SBOM   : {args.output_bom}")
    print(f"Report     : {args.report}")
    print(
        f"NIS-SBOM v1.0 적합성 — 충족 {summary['ok']} / 부분 {summary['part']} / "
        f"미충족 {summary['miss']} / 해당없음 {summary['na']} "
        f"(커버리지 {summary['score_pct']}%)"
    )
    for item in report["items"]:
        mark = {"ok": "O", "part": "△", "miss": "X", "na": "-"}[item["status"]]
        print(f"  [{mark}] {item['n']:>2}. {item['field']:<28} {item['detail']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
