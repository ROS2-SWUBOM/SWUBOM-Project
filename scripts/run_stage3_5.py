"""
Colab에서 내려받은 LLM 분류 결과를 stage2_metadata.json에 반영.

실행: python scripts/run_stage3_5.py
입력: output/stage2_metadata.json
      output/llm_classification_result.json
출력: output/stage2_metadata.json (in-place 업데이트)
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> None:
    stage2_path = ROOT / "output" / "stage2_metadata.json"
    llm_path = ROOT / "output" / "llm_classification_result.json"

    if not stage2_path.exists():
        print(f"[ERROR] 입력 파일 없음: {stage2_path}")
        sys.exit(1)

    if not llm_path.exists():
        print(f"[ERROR] LLM 결과 파일 없음: {llm_path}")
        print("  → Colab 노트북 실행 후 llm_classification_result.json을 output/ 폴더에 넣으세요.")
        sys.exit(1)

    stage2 = json.loads(stage2_path.read_text(encoding="utf-8"))
    llm_results = {
        r["package"]: r
        for r in json.loads(llm_path.read_text(encoding="utf-8"))
    }

    updated = 0
    for pkg in stage2.get("packages", []):
        if pkg.get("ecosystem") != "unknown":
            continue
        llm = llm_results.get(pkg.get("name", ""))
        if not llm:
            continue
        pkg.setdefault("security_status", {}).update({
            "llm_classification": llm.get("classification", "unknown_unverified_package"),
            "llm_confidence": llm.get("confidence", 0.0),
            "llm_reason": llm.get("reason", ""),
            "classification_method": llm.get("classification_method", "llm_inference"),
        })
        updated += 1

    stage2_path.write_text(
        json.dumps(stage2, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[OK] {updated}개 unknown 패키지에 LLM 결과 반영 → {stage2_path}")


if __name__ == "__main__":
    main()
