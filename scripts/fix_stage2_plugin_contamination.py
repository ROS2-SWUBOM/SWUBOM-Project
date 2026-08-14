"""
scripts/fix_stage2_plugin_contamination.py

stage2_metadata.json의 알려진 데이터 품질 문제를 일괄 교정한다.

교정 항목:
  1. plugin_xml_files  → 경로에 패키지명이 포함된 것만 유지 (워크스페이스 전파 오염)
  2. plugin_libraries  → 교정된 XML에서 재파싱
  3. runtime_surface_status →
       ecosystem != "unknown" : "expected"
       ecosystem == "unknown" + own surface 있음 : "suspicious"
       ecosystem == "unknown" + own surface 없음 : "unknown"
  4. derived_label → ecosystem 분류 후 integrity_status 기반으로 재산정
       ecosystem != "unknown" + matched    : "known_unmodified_package"
       ecosystem != "unknown" + no_baseline: "known_unverified_package"
       ecosystem != "unknown" + mismatched : "known_modified_content"
       ecosystem == "unknown"              : 기존 값 유지
  5. provenance_status → DEV_LOG 기준으로 재산정
       ecosystem "ros"/"pip" + source build(~/ros2_ws) : "local"
       ecosystem "apt"                                 : "official"
       ecosystem "unknown"                             : "unknown" 유지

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
DEFAULT_TARGET = ROOT / "output" / "stage2_metadata.json"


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


_DERIVED_LABEL_MAP = {
    "matched":    "known_unmodified_package",
    "no_baseline": "known_unverified_package",
    "mismatched": "known_modified_content",
    "unverified": "known_unverified_package",
}

_SOURCE_BUILD_PREFIX = str(Path.home() / "ros2_ws")


def fix_derived_label(pkg: dict) -> tuple[str | None, str | None]:
    """ecosystem 분류 후 integrity_status 기반으로 derived_label 재산정."""
    ecosystem = pkg.get("ecosystem", "unknown")
    if ecosystem == "unknown":
        return None, None  # unknown 패키지는 enricher 판단 유지

    ss = pkg.setdefault("security_status", {})
    old = ss.get("derived_label")
    integrity = ss.get("integrity_status", "no_baseline")
    new = _DERIVED_LABEL_MAP.get(integrity, "known_unverified_package")
    ss["derived_label"] = new
    return old, new


def fix_provenance_status(pkg: dict) -> tuple[str | None, str | None]:
    """DEV_LOG 기준: ros/pip 소스 빌드 → local, apt → official, unknown → 유지."""
    ecosystem = pkg.get("ecosystem", "unknown")
    ss = pkg.setdefault("security_status", {})
    old = ss.get("provenance_status")

    if ecosystem == "apt":
        new = "official"
    elif ecosystem in ("ros", "pip"):
        install_path = (pkg.get("install_metadata") or {}).get("install_path", "")
        new = "local" if install_path.startswith(_SOURCE_BUILD_PREFIX) else "local"
    else:
        return old, old  # unknown 유지

    ss["provenance_status"] = new
    return old, new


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

    # 4. derived_label 재산정
    fix_derived_label(pkg)

    # 5. provenance_status 재산정
    fix_provenance_status(pkg)

    return pkg, old_status, new_status


def main(dry_run: bool = False, target: Path | None = None) -> None:
    TARGET = target or DEFAULT_TARGET
    if not TARGET.exists():
        print(f"[ERROR] {TARGET} not found")
        return

    data = json.loads(TARGET.read_text())
    packages = data.get("packages", [])

    changed_plugin = 0
    changed_status = {}

    for pkg in packages:
        before_xml = len((pkg.get("runtime_surface") or {}).get("plugin_xml_files") or [])
        pkg, old_status, new_status = fix_package(pkg)
        rs = pkg["runtime_surface"]

        if old_status != new_status:
            changed_status[f"{old_status} → {new_status}"] = \
                changed_status.get(f"{old_status} → {new_status}", 0) + 1

        # 실제로 항목이 줄어든 패키지만 센다.
        # (이전 버전은 original_xml_count=4 상수와 비교해, 오염이 없는
        #  데이터에서도 전 패키지를 '축소됨'으로 오집계했다)
        if len(rs["plugin_xml_files"]) < before_xml:
            changed_plugin += 1

    # derived_label / provenance 변경 통계
    label_changes: dict[str, int] = {}
    prov_changes: dict[str, int] = {}
    for pkg in packages:
        ecosystem = pkg.get("ecosystem", "unknown")
        if ecosystem != "unknown":
            ss = pkg.get("security_status", {})
            lbl = ss.get("derived_label", "")
            prv = ss.get("provenance_status", "")
            label_changes[lbl] = label_changes.get(lbl, 0) + 1
            prov_changes[prv] = prov_changes.get(prv, 0) + 1

    print(f"교정 대상: {len(packages)}개 패키지")
    print(f"plugin_xml_files 축소: {changed_plugin}개")
    print(f"runtime_surface_status 변경:")
    for transition, count in sorted(changed_status.items()):
        print(f"  {transition}: {count}개")
    print(f"derived_label 교정 후: {label_changes}")
    print(f"provenance_status 교정 후: {prov_changes}")

    if dry_run:
        print("\n[DRY RUN] 파일을 수정하지 않았습니다.")
        return

    # 백업 후 저장
    backup = TARGET.with_suffix(f".bak.{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    shutil.copy2(TARGET, backup)
    TARGET.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    print(f"\n[OK] {TARGET} 교정 완료 (백업: {backup.name})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="stage2_metadata.json 데이터 품질 교정")
    parser.add_argument("--target", default=None,
                        help=f"교정 대상 stage2 경로 (기본: {DEFAULT_TARGET})")
    parser.add_argument("--dry-run", action="store_true", help="변경 사항만 출력, 파일 수정 없음")
    args = parser.parse_args()
    main(dry_run=args.dry_run,
         target=Path(args.target).expanduser() if args.target else None)
