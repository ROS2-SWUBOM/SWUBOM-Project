"""
scripts/fix_stage2_plugin_contamination.py

stage2_metadata.json의 plugin 오염 데이터를 교정한다.

문제:
  stage1 수집기가 워크스페이스 전체 plugin XML을 모든 패키지에 공유함.
  → plugin_xml_files, plugin_libraries 오염 → runtime_surface_status 오판

교정 내용:
  1. plugin_xml_files  → 경로에 패키지명이 포함된 것만 유지
  2. plugin_libraries  → 교정된 XML에서 재파싱
  3. runtime_surface_status →
       ecosystem != "unknown" : "expected"  (알려진 패키지, plugin 오염이 유일한 "suspicious" 근거)
       ecosystem == "unknown" + own surface 있음 : "suspicious" 유지
       ecosystem == "unknown" + own surface 없음 : "unknown"

사용법:
  python scripts/fix_stage2_plugin_contamination.py [--dry-run]
"""

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "output" / "stage2_metadata.json"


def parse_plugin_library_paths(xml_path: str) -> list[str]:
    try:
        root = ElementTree.parse(xml_path).getroot()
        return [lib.get("path") for lib in root.iter("library") if lib.get("path")]
    except (ElementTree.ParseError, OSError):
        return []


def has_own_surface(rs: dict) -> bool:
    """plugin 데이터를 제외하고 실행 표면이 있는지 판단."""
    return bool(
        rs.get("executables") or
        rs.get("launch_files")
    )


def derive_runtime_surface_status(pkg: dict, corrected_plugin_libs: list[str]) -> str:
    ecosystem = pkg.get("ecosystem", "unknown")
    rs = pkg.get("runtime_surface", {})

    if ecosystem != "unknown":
        # 알려진 패키지: 실행 표면 보유는 정상. "expected"로 교정.
        return "expected"

    # unknown 패키지: plugin 교정 후에도 실행 표면이 있으면 suspicious
    surface_exists = bool(
        rs.get("executables") or
        rs.get("launch_files") or
        corrected_plugin_libs
    )
    return "suspicious" if surface_exists else "unknown"


def fix_package(pkg: dict) -> dict:
    name = pkg.get("name", "")
    rs = pkg.setdefault("runtime_surface", {})

    # 1. plugin_xml_files 교정
    original_xmls = rs.get("plugin_xml_files", [])
    own_xmls = [x for x in original_xmls if name and name in x]
    rs["plugin_xml_files"] = own_xmls

    # 2. plugin_libraries 재파싱
    corrected_libs: list[str] = []
    for xml_path in own_xmls:
        corrected_libs.extend(parse_plugin_library_paths(xml_path))
    rs["plugin_libraries"] = corrected_libs

    # 3. runtime_surface_status 재산정
    old_status = pkg.get("security_status", {}).get("runtime_surface_status")
    new_status = derive_runtime_surface_status(pkg, corrected_libs)
    pkg.setdefault("security_status", {})["runtime_surface_status"] = new_status

    return pkg, old_status, new_status


def main(dry_run: bool = False) -> None:
    if not TARGET.exists():
        print(f"[ERROR] {TARGET} not found")
        return

    data = json.loads(TARGET.read_text())
    packages = data.get("packages", [])

    changed_plugin = 0
    changed_status = {}

    for pkg in packages:
        pkg, old_status, new_status = fix_package(pkg)
        rs = pkg["runtime_surface"]

        if old_status != new_status:
            changed_status[f"{old_status} → {new_status}"] = \
                changed_status.get(f"{old_status} → {new_status}", 0) + 1

        original_xml_count = 4  # 워크스페이스 전체: 4개 공유
        if len(rs["plugin_xml_files"]) < original_xml_count:
            changed_plugin += 1

    print(f"교정 대상: {len(packages)}개 패키지")
    print(f"plugin_xml_files 축소: {changed_plugin}개")
    print(f"runtime_surface_status 변경:")
    for transition, count in sorted(changed_status.items()):
        print(f"  {transition}: {count}개")

    if dry_run:
        print("\n[DRY RUN] 파일을 수정하지 않았습니다.")
        return

    # 백업 후 저장
    backup = TARGET.with_suffix(f".bak.{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    shutil.copy2(TARGET, backup)
    TARGET.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    print(f"\n[OK] {TARGET} 교정 완료 (백업: {backup.name})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="변경 사항만 출력, 파일 수정 없음")
    args = parser.parse_args()
    main(dry_run=args.dry_run)
