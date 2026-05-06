"""
ros2_sbom/collectors/package_parser.py

Stage 1 - package.xml 파서
- buildtool_depend / build_depend / exec_depend / test_depend 타입별 분리 수집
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


# models/package.py 완성되면 아래로 교체
# from ros2_sbom.models.package import Package
class Package:
    def __init__(self, name: str):
        self.name = name
        self.depends = {
            "buildtool": [],
            "build":     [],
            "exec":      [],
            "test":      [],
        }
        self.rosdep = []
        self.resolved = {
            "apt":     [],
            "pip":     [],
            "ros":     [],
            "unknown": [],
        }


logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def unique_names(depends) -> list:
    """
    catkin_pkg 의존성 객체 리스트에서 name만 추출하고 중복 제거
    """
    seen = set()
    result = []

    for dep in depends:
        if dep.name not in seen:
            seen.add(dep.name)
            result.append(dep.name)

    return result


def parse_package_xml(path) -> Package:
    """
    package.xml 하나를 파싱해서 Package 객체 반환

    Parameters
    ----------
    path : str | Path
        package.xml 파일 경로 또는 상위 디렉터리 경로

    Returns
    -------
    Package
    """
    p = Path(path)

    # 디렉터리면 안의 package.xml 찾기
    if p.is_dir():
        p = p / "package.xml"

    if not p.exists():
        raise FileNotFoundError(f"package.xml 없음: {p}")

    # catkin_pkg로 파싱
    try:
        catkin = parse_package(str(p))
    except Exception as e:
        raise ValueError(f"파싱 실패 ({p}): {e}")

    pkg = Package(name=catkin.name)

    # 의존성 타입별 분리
    pkg.depends["buildtool"] = unique_names(catkin.buildtool_depends)
    pkg.depends["build"]     = unique_names(catkin.build_depends)
    pkg.depends["exec"]      = unique_names(catkin.exec_depends)
    pkg.depends["test"]      = unique_names(catkin.test_depends)

    # rosdep 키 = buildtool+build+exec+test 합집합
    # rosdep_parser.py가 이 값을 apt/pip/ros로 매핑함
    seen = set()
    for dep_type in ["buildtool", "build", "exec", "test"]:
        for dep in pkg.depends[dep_type]:
            if dep not in seen:
                seen.add(dep)
                pkg.rosdep.append(dep)

    logger.info(
        "%s | buildtool=%d  build=%d  exec=%d  test=%d",
        pkg.name,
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
    root = Path(workspace_root)
    if not root.exists():
        raise FileNotFoundError(f"경로 없음: {root}")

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
    return {
        "name":    pkg.name,
        "depends": pkg.depends,
        "rosdep":  pkg.rosdep,
    }


# ---------------------------------------------------------------------------
# 단독 실행
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python package_parser.py <경로>")
        print("  단일 패키지: python package_parser.py ~/test_pkg/")
        print("  워크스페이스: python package_parser.py ~/ros2_ws/src/")
        sys.exit(1)

    target = Path(sys.argv[1])

    # 단일 패키지 vs 워크스페이스 자동 판별
    if target.is_file() and target.name == "package.xml":
        result = [parse_package_xml(target)]
    elif (target / "package.xml").exists():
        result = [parse_package_xml(target)]
    else:
        result = parse_workspace(target)

    print(json.dumps([to_dict(p) for p in result], indent=2, ensure_ascii=False))
