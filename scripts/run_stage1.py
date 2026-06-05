#!/usr/bin/env python3
"""Stage 1 실행 스크립트.

사용법:
    python3 scripts/run_stage1.py

사전 준비:
    python3 scripts/fetch_rosdep.py   # 최초 1회 또는 업데이트 시
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ros2_sbom.collectors.collector_service import CollectorService

BASE_YAML = PROJECT_ROOT / "data" / "base.yaml"
PYTHON_YAML = PROJECT_ROOT / "data" / "python.yaml"
OUTPUT_STAGE1_PATH = PROJECT_ROOT / "output" / "stage1_metadata.json"
OUTPUT_STAGE2_PATH = PROJECT_ROOT / "output" / "stage2_metadata.json"

if not BASE_YAML.exists() or not PYTHON_YAML.exists():
    print("[ERROR] rosdep 데이터 파일이 없습니다. 먼저 실행하세요:")
    print("        python3 scripts/fetch_rosdep.py")
    sys.exit(1)

service = CollectorService(
    workspace_src=Path("~/ros2_ws/src").expanduser(),
    install_dir=Path("~/ros2_ws/install").expanduser(),
    rosdep_base_yaml=BASE_YAML,
    rosdep_python_yaml=PYTHON_YAML,
)

result = service.collect_all_metadata()

service.save_json(result, OUTPUT_STAGE1_PATH)
service.save_json(result, OUTPUT_STAGE2_PATH)

print(f"\n=== Stage 1 완료 ===")
print(f"총 패키지:    {result['package_count']}개")
print(f"Stage 1 저장: {OUTPUT_STAGE1_PATH}")
print(f"Stage 2 저장: {OUTPUT_STAGE2_PATH}")