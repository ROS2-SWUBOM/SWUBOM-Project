#!/usr/bin/env python3
"""Stage 1 + 2 실행 스크립트.

사용법:
    python3 scripts/run_stage1.py
    python3 scripts/run_stage1.py --workspace-src ~/linorobot_ws/src \
                                  --install-dir ~/linorobot_ws/install \
                                  --output-dir output/linorobot2
    python3 scripts/run_stage1.py --write-baseline

사전 준비:
    python3 scripts/fetch_rosdep.py   # 최초 1회 또는 업데이트 시
"""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ros2_sbom.collectors.collector_service import CollectorService


def main() -> int:
    parser = argparse.ArgumentParser(description="Stage 1 + 2 메타데이터 수집")
    parser.add_argument("--workspace-src", default="~/ros2_ws/src",
                        help="ROS2 워크스페이스 src 경로 (기본: ~/ros2_ws/src)")
    parser.add_argument("--install-dir", default="~/ros2_ws/install",
                        help="colcon install 경로 (기본: ~/ros2_ws/install)")
    parser.add_argument("--output-dir", default=None,
                        help="산출물 디렉토리 (기본: <project>/output)")
    parser.add_argument("--base-yaml", default=None,
                        help="rosdep base.yaml (기본: <project>/data/base.yaml)")
    parser.add_argument("--python-yaml", default=None,
                        help="rosdep python.yaml (기본: <project>/data/python.yaml)")
    parser.add_argument("--write-baseline", action="store_true",
                        help="스캔 결과를 무결성 baseline으로 기록")
    parser.add_argument("--no-security", action="store_true",
                        help="보안 메타데이터 수집 생략 (빠른 확인용)")
    args = parser.parse_args()

    base_yaml = Path(args.base_yaml).expanduser() if args.base_yaml else PROJECT_ROOT / "data" / "base.yaml"
    python_yaml = Path(args.python_yaml).expanduser() if args.python_yaml else PROJECT_ROOT / "data" / "python.yaml"
    output_dir = Path(args.output_dir).expanduser() if args.output_dir else PROJECT_ROOT / "output"

    workspace_src = Path(args.workspace_src).expanduser()
    install_dir = Path(args.install_dir).expanduser()

    if not base_yaml.exists() or not python_yaml.exists():
        print("[ERROR] rosdep 데이터 파일이 없습니다. 먼저 실행하세요:")
        print("        python3 scripts/fetch_rosdep.py")
        return 1

    if not workspace_src.exists():
        print(f"[ERROR] workspace_src 경로가 없습니다: {workspace_src}")
        return 1

    if not install_dir.exists():
        print(f"[WARN] install 경로가 없습니다: {install_dir}")
        print("       빌드되지 않은 패키지는 파일 수집·무결성 검증이 생략됩니다.")

    print(f"workspace_src : {workspace_src}")
    print(f"install_dir   : {install_dir}")
    print(f"output_dir    : {output_dir}")
    if args.write_baseline:
        print("baseline      : 기록 모드 (data/baselines/)")
    print()

    service = CollectorService(
        workspace_src=workspace_src,
        install_dir=install_dir,
        rosdep_base_yaml=base_yaml,
        rosdep_python_yaml=python_yaml,
        enable_security_enrichment=not args.no_security,
        write_baseline=args.write_baseline,
    )

    result = service.collect_all_metadata()

    stage1_path = output_dir / "stage1_metadata.json"
    stage2_path = output_dir / "stage2_metadata.json"
    service.save_json(result, stage1_path)
    service.save_json(result, stage2_path)

    installed = sum(1 for p in result.get("packages", []) if p.get("file_hashes"))

    print("\n=== Stage 1 완료 ===")
    print(f"총 패키지:    {result['package_count']}개")
    print(f"파일 수집됨:  {installed}개 (미빌드 {result['package_count'] - installed}개)")
    print(f"Stage 1 저장: {stage1_path}")
    print(f"Stage 2 저장: {stage2_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
