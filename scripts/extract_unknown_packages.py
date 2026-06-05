"""
Stage 2 결과에서 ecosystem == "unknown" 패키지만 추출해
Colab 업로드용 JSON 생성.

실행: python scripts/extract_unknown_packages.py
입력: output/stage2_metadata.json
출력: output/unknown_packages.json
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ros2_sbom.resolver.unknown_classifier import build_unknown_package_summary_from_dict


def main() -> None:
    stage2_path = ROOT / "output" / "stage2_metadata.json"
    out_path = ROOT / "output" / "unknown_packages.json"

    if not stage2_path.exists():
        print(f"[ERROR] 입력 파일 없음: {stage2_path}")
        print("  → python scripts/run_stage2.py 먼저 실행하세요.")
        sys.exit(1)

    stage2 = json.loads(stage2_path.read_text(encoding="utf-8"))
    packages = stage2.get("packages", [])

    unknowns = [
        build_unknown_package_summary_from_dict(pkg)
        for pkg in packages
        if pkg.get("ecosystem") == "unknown"
    ]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(unknowns, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[OK] {len(unknowns)}개 unknown 패키지 추출 → {out_path}")


if __name__ == "__main__":
    main()
