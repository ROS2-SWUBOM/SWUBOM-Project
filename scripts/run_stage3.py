from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_STAGE2_INPUT = PROJECT_ROOT / "output" / "stage2_metadata.json"
FALLBACK_STAGE1_INPUT = PROJECT_ROOT / "output" / "stage1_metadata.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "output" / "ros2_sbom.cdx.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate the ROS 2 CycloneDX Extended SBOM."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Stage metadata JSON input path. Defaults to stage2_metadata.json, then falls back to stage1_metadata.json.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="CycloneDX JSON output path.",
    )
    parser.add_argument(
        "--product-name",
        default=None,
        help="NIS ⑥ 제품명 (SBOM metadata.component). 생략하면 NISEnricher 기본값.",
    )
    parser.add_argument(
        "--product-version",
        default=None,
        help="NIS 제품 버전. 생략하면 NISEnricher 기본값.",
    )
    args = parser.parse_args(argv)

    input_path = _resolve_input_path(args.input)
    stage_data = _read_json(input_path)

    from ros2_sbom.sbom.sbom_generator import SBOMGenerator
    from ros2_sbom.sbom.cve_enricher import CVEEnricher
    from ros2_sbom.sbom.nis_enricher import NISEnricher
    from ros2_sbom.sbom.nis_validator import NISValidator

    # CVE 스캔 전에 package.xml 버전을 주입해 purl을 버전 고정(pinned)시킨다
    filled = NISEnricher.backfill_stage_versions(stage_data)
    if filled:
        print(f"NIS version backfill: {filled} packages pinned from package.xml")

    bom = SBOMGenerator().generate(stage_data)
    bom = CVEEnricher().enrich(bom)               #CVE 얹기 bom.to_dict() → ros2_sbom.cdx.json
    payload = bom.to_dict() if hasattr(bom, "to_dict") else bom
    if not isinstance(payload, dict):
        raise TypeError("SBOMGenerator.generate() must return a CycloneDXBOM or dictionary.")

    # 국정원 NIS-SBOM 기본항목(표 35) 주입 + 적합성 리포트
    output_dir = args.output.parent
    product = {k: v for k, v in (("product_name", args.product_name),
                                 ("product_version", args.product_version)) if v}
    payload = NISEnricher(serial_file=output_dir / ".nis_serial.json", **product).enrich(
        payload,
        stage2_data=stage_data,
        workspace_src=stage_data.get("workspace"),
    )
    # ⑳ 채점용 스캔 실측치 — 매칭 0건과 "스캔 안 함"을 구분한다
    scanned = sum(1 for c in payload.get("components", []) if c.get("purl"))
    cve_stats = {
        "packages_scanned": scanned,
        "total_matches": len(payload.get("vulnerabilities", [])),
    }
    nis_report = NISValidator().validate(payload, cve_report=cve_stats)
    report_path = output_dir / "nis_compliance_report.json"
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(nis_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"NIS-SBOM compliance: ok {nis_report['summary']['ok']} / part "
        f"{nis_report['summary']['part']} / miss {nis_report['summary']['miss']} "
        f"(score {nis_report['summary']['score_pct']}%) -> {report_path}"
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    component_count = len(payload.get("components", []))
    print(f"Input: {input_path}")
    print(f"Generated {component_count} components: {args.output}")
    return 0


def _resolve_input_path(input_path: Path | None) -> Path:
    if input_path is not None:
        if not input_path.exists():
            raise FileNotFoundError(f"Input metadata file not found: {input_path}")
        return input_path

    if DEFAULT_STAGE2_INPUT.exists():
        return DEFAULT_STAGE2_INPUT

    if FALLBACK_STAGE1_INPUT.exists():
        print(
            f"[WARN] {DEFAULT_STAGE2_INPUT} not found. "
            f"Falling back to {FALLBACK_STAGE1_INPUT}."
        )
        return FALLBACK_STAGE1_INPUT

    raise FileNotFoundError(
        "No metadata input found. Expected one of:\n"
        f"  - {DEFAULT_STAGE2_INPUT}\n"
        f"  - {FALLBACK_STAGE1_INPUT}\n"
        "Run Stage 1/2 first or pass --input explicitly."
    )


def _read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as input_file:
        data = json.load(input_file)
    if not isinstance(data, dict):
        raise ValueError("Stage metadata JSON root must be an object.")
    return data


if __name__ == "__main__":
    raise SystemExit(main())
