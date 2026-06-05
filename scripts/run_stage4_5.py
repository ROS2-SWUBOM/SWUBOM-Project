"""
SCTS 집계 실행 스크립트.

실행: python scripts/run_stage4_5.py
      python scripts/run_stage4_5.py --impact output/stage5_impact.json (선택)
입력: output/stage2_metadata.json
출력: output/scts_report.json
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ros2_sbom.analyzer.scts import SCTSAggregator


def main() -> None:
    parser = argparse.ArgumentParser(description="Run SCTS aggregation (Stage 4.5)")
    parser.add_argument(
        "--stage2",
        default=str(ROOT / "output" / "stage2_metadata.json"),
        help="stage2 metadata JSON 경로 (기본: output/stage2_metadata.json)",
    )
    parser.add_argument(
        "--impact",
        default=None,
        help="stage5 impact JSON 경로 (선택, 없으면 impact_exposure=0.0)",
    )
    parser.add_argument(
        "--output",
        default=str(ROOT / "output" / "scts_report.json"),
        help="출력 경로 (기본: output/scts_report.json)",
    )
    args = parser.parse_args()

    stage2_path = Path(args.stage2)
    out_path = Path(args.output)

    if not stage2_path.exists():
        print(f"[ERROR] 입력 파일 없음: {stage2_path}")
        sys.exit(1)

    stage2 = json.loads(stage2_path.read_text(encoding="utf-8"))

    impact_map = None
    if args.impact:
        impact_path = Path(args.impact)
        if impact_path.exists():
            impact_map = json.loads(impact_path.read_text(encoding="utf-8"))
            print(f"[INFO] Impact 데이터 로드: {impact_path}")
        else:
            print(f"[WARN] Impact 파일 없음 (무시): {impact_path}")

    aggregator = SCTSAggregator()
    reports = aggregator.aggregate_all(stage2, impact_map)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_packages": len(reports),
        "weight_basis": SCTSAggregator.WEIGHTS,
        "reports": [r.to_dict() for r in reports],
    }
    out_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[OK] {len(reports)}개 패키지 SCTS 집계 완료 → {out_path}")

    sorted_reports = sorted(reports, key=lambda r: r.weighted_total)
    print("\n[하위 5개 패키지 (위험도 높음)]")
    for r in sorted_reports[:5]:
        print(f"  {r.package_name}: {r.weighted_total:.4f}")


if __name__ == "__main__":
    main()
