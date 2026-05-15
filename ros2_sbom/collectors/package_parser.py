"""
ros2_sbom/collectors/package_parser.py

Stage 1 - package.xml 파서
- buildtool_depend / build_depend / exec_depend / test_depend 타입별 분리 수집
- version / licenses / maintainers SBOM 핵심 메타데이터 수집
- 버전 제약 조건 수집 (version_lt / lte / eq / gte / gt)
- catkin_pkg 라이브러리 사용
"""

import json
import sys
import logging
from pathlib import Path

try:
    from catkin_pkg.package import parse_package
except ImportError:
    raise ImportError(
        "catkin_pkg가 없습니다.\n"
        "설치: pip install catkin_pkg"
    )

from ros2_sbom.models.package import Package, DependencyEntry, MaintainerEntry


logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def parse_package_xml(path) -> Package:
    """
    package.xml 하나를 파싱해서 Package 객체 반환
    """
    p = Path(path).expanduser()

    if p.is_dir():
        p = p / "package.xml"

    if not p.exists():
        raise FileNotFoundError(f"package.xml 없음: {p}")

    if not p.is_file():
        raise FileNotFoundError(f"유효한 파일이 아님: {p}")

    try:
        catkin = parse_package(str(p))
    except Exception as e:
        raise ValueError(f"파싱 실패 ({p}): {e}") from e

    pkg = Package(name=catkin.name)

    # SBOM 핵심 메타데이터
    pkg.version = str(catkin.version) if catkin.version else ""
    pkg.description = (catkin.description or "").strip()
    pkg.licenses = [str(license_) for license_ in catkin.licenses]
    pkg.maintainers = [
        MaintainerEntry(name=m.name, email=m.email or None)
        for m in catkin.maintainers
    ]

    # 의존성 타입별 분리
    pkg.depends["buildtool"] = _to_entries(catkin.buildtool_depends)
    pkg.depends["build"] = _to_entries(catkin.build_depends)
    pkg.depends["exec"] = _to_entries(catkin.exec_depends)
    pkg.depends["test"] = _to_entries(catkin.test_depends)

    # rosdep 키 = buildtool + build + exec + test 합집합
    # classifier.py의 입력
    seen = set()
    for dep_type in ("buildtool", "build", "exec", "test"):
        for entry in pkg.depends[dep_type]:
            if entry.name not in seen:
                seen.add(entry.name)
                pkg.rosdep.append(entry.name)

    logger.info(
        "%s | version=%s  buildtool=%d  build=%d  exec=%d  test=%d",
        pkg.name,
        pkg.version or "?",
        len(pkg.depends["buildtool"]),
        len(pkg.depends["build"]),
        len(pkg.depends["exec"]),
        len(pkg.depends["test"]),
    )

    return pkg


def parse_workspace(workspace_root) -> list:
    """
    워크스페이스 전체를 재귀 탐색해서 모든 package.xml 파싱

    Parameters
    ----------
    workspace_root : str | Path

    Returns
    -------
    list[Package]
    """
    root = Path(workspace_root).expanduser()

    if not root.exists():
        raise FileNotFoundError(f"경로 없음: {root}")

    if not root.is_dir():
        raise NotADirectoryError(f"디렉터리가 아님: {root}")

    xml_files = sorted(root.rglob("package.xml"))

    if not xml_files:
        logger.warning("package.xml 없음: %s", root)
        return []

    packages = []

    for xml in xml_files:
        try:
            packages.append(parse_package_xml(xml))
        except Exception as e:
            logger.warning("건너뜀 (%s): %s", xml, e)

    logger.info("총 %d개 패키지 파싱 완료", len(packages))

    return packages


def to_dict(pkg: Package) -> dict:
    """
    Stage 1 출력 형식으로 변환
    """
    return pkg.to_dict()


# ---------------------------------------------------------------------------
# 내부 헬퍼
# ---------------------------------------------------------------------------

def _to_entries(dep_list) -> list:
    """
    catkin_pkg Dependency 객체 리스트를 DependencyEntry 리스트로 변환.
    같은 이름의 의존성이 중복될 경우 먼저 나온 항목을 유지한다.
    """
    seen = set()
    entries = []

    for dep in dep_list:
        if dep.name in seen:
            continue

        seen.add(dep.name)

        entries.append(
            DependencyEntry(
                name=dep.name,
                version_lt=dep.version_lt,
                version_lte=dep.version_lte,
                version_eq=dep.version_eq,
                version_gte=dep.version_gte,
                version_gt=dep.version_gt,
            )
        )

    return entries


# ---------------------------------------------------------------------------
# 단독 실행
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python -m ros2_sbom.collectors.package_parser <경로>")
        print("  단일 패키지: python -m ros2_sbom.collectors.package_parser ~/test_pkg/")
        print("  워크스페이스: python -m ros2_sbom.collectors.package_parser ~/ros2_ws/src/")
        sys.exit(1)

    target = Path(sys.argv[1]).expanduser()

    if target.is_file() and target.name == "package.xml":
        result = [parse_package_xml(target)]
    elif target.is_dir() and (target / "package.xml").exists():
        result = [parse_package_xml(target)]
    else:
        result = parse_workspace(target)

    print(json.dumps(
        [to_dict(pkg) for pkg in result],
        indent=2,
        ensure_ascii=False,
    ))
