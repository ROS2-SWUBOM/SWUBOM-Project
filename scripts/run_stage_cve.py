#!/usr/bin/env python3
"""
scripts/run_stage_cve.py

CVE 매칭 단계 (하이브리드 설계의 'CVE' 트랙).
pip 패키지(PyPI)에 대해서만 OSV.dev 로 취약점을 매칭한다.
ROS/apt 패키지는 행위 기반(Stage 4)이 담당하므로 여기서 다루지 않는다.

입력 (둘 중 하나 이상):
    --requirements path/to/requirements.txt
    --stage2 output/stage2_metadata.json   (resolved[].pip 사용)

출력:
    --out output/cve_findings.json

옵션:
    --offline   네트워크 없이 캐시만 사용 (재현/시연용)

예:
    python scripts/run_stage_cve.py --requirements experiments/.../requirements.txt
    python scripts/run_stage_cve.py --stage2 output/stage2_metadata.json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ros2_sbom.vulns.matcher import CVEMatcher, PipPackage
from ros2_sbom.vulns.osv_client import OSVClient

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

DEFAULT_OUT = ROOT / "output" / "cve_findings.json"


def main() -> int:
    args = parse_args()

    if not args.requirements and not args.stage2:
        print("[ERROR] --requirements 또는 --stage2 중 하나는 필요합니다.")
        return 1

    client = OSVClient(offline=args.offline)
    matcher = CVEMatcher(client=client)

    packages: list[PipPackage] = []
    unpinned_notes: list[str] = []

    if args.requirements:
        pinned, unpinned = matcher.parse_requirements(args.requirements)
        packages.extend(pinned)
        unpinned_notes.extend(unpinned)

    if args.stage2:
        stage2_path = Path(args.stage2)
        if not stage2_path.exists():
            print(f"[ERROR] stage2 메타데이터 없음: {stage2_path}")
            return 1
        stage2 = json.loads(stage2_path.read_text(encoding="utf-8"))
        packages.extend(matcher.extract_pip_from_stage2(stage2))

    logger.info("=== CVE matching started ===")
    logger.info("조회 대상 pip 패키지: %d개 (핀 고정)", len(packages))
    if unpinned_notes:
        logger.info("매칭 제외(버전 미고정 등): %d개", len(unpinned_notes))

    report = matcher.match(packages)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_data = report.to_dict()
    out_data["excluded_unpinned"] = unpinned_notes
    out_path.write_text(
        json.dumps(out_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # 요약
    print(f"\n=== CVE Matching Summary ===")
    print(f"스캔한 pip 패키지   : {report.packages_scanned}")
    print(f"취약점 있는 패키지  : {report.packages_with_vulns}")
    print(f"총 매칭             : {len(report.matches)}")
    if unpinned_notes:
        print(f"버전 미고정 제외    : {len(unpinned_notes)}")
        for note in unpinned_notes:
            print(f"    - {note}")

    if report.matches:
        print("\n--- 매칭된 취약점 ---")
        for m in report.matches:
            print(f"  {m.summary_line()}")
            if m.cvss:
                print(f"      CVSS: {m.cvss}")
    else:
        print("\n취약점이 매칭되지 않았습니다.")

    logger.info("=== CVE matching completed ===")
    logger.info("Output: %s", out_path)
    return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Stage CVE: pip 패키지 OSV 취약점 매칭")
    p.add_argument("--requirements", type=Path, help="requirements.txt 경로")
    p.add_argument("--stage2", type=Path, help="stage2_metadata.json 경로")
    p.add_argument("--out", type=Path, default=DEFAULT_OUT, help="출력 JSON 경로")
    p.add_argument("--offline", action="store_true", help="네트워크 없이 캐시만 사용")
    return p.parse_args()


if __name__ == "__main__":
    sys.exit(main())