"""
ros2_sbom/collectors/collector_service.py

Stage 1 - Collector Orchestrator

역할
- package.xml 메타데이터 수집
- install/ 실제 설치 상태 수집
- rosdep 매핑 결과 통합 (추후 연결)
- 최종 metadata JSON 생성
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

# collectors
from ros2_sbom.collectors.package_parser import (
    parse_workspace,
    to_dict,
)

from ros2_sbom.collectors.install_collector import (
    collect,
)

#rosdep parser
from ros2_sbom.collectors.rosdep_parser import (
    resolve_rosdeps,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s"
)

logger = logging.getLogger(__name__)


class CollectorService:

    def __init__(
        self,
        workspace_src: str | Path,
        install_dir: str | Path,
        rosdep_base_yaml: str | Path,
        rosdep_python_yaml: str | Path,
    ):

        self.workspace_src = Path(workspace_src)
        self.install_dir = Path(install_dir)

        self.rosdep_base_yaml = Path(
            rosdep_base_yaml
        )

        self.rosdep_python_yaml = Path(
            rosdep_python_yaml
        )

    # ------------------------------------------------------------------
    # 전체 파이프라인 실행
    # ------------------------------------------------------------------

    def collect_all_metadata(self) -> dict:

        logger.info("=== Stage 1 Collector 시작 ===")

        # 1. package.xml 파싱
        packages = self.collect_package_metadata()

        # 2. install 상태 수집
        installed = self.collect_install_metadata()

        # 3. rosdep 매핑 (추후 연결)
        resolved = self.collect_rosdep_metadata(packages)

        # 4. 통합
        merged = self.merge_results(
            packages,
            installed,
            resolved,
        )

        logger.info("=== Stage 1 Collector 완료 ===")

        return merged

    # ------------------------------------------------------------------
    # package.xml
    # ------------------------------------------------------------------

    def collect_package_metadata(self) -> list[dict]:

        logger.info("package.xml 파싱 시작")

        parsed_packages = parse_workspace(self.workspace_src)

        result = [
            to_dict(pkg)
            for pkg in parsed_packages
        ]

        logger.info(
            "package.xml 파싱 완료 (%d개)",
            len(result)
        )

        return result

    # ------------------------------------------------------------------
    # install/
    # ------------------------------------------------------------------

    def collect_install_metadata(self) -> list[dict]:

        logger.info("install metadata 수집 시작")

        installed_packages = collect(self.install_dir)

        result = []

        for pkg in installed_packages:

            result.append({
                "name": pkg.name,
                "version": pkg.version,
                "install_path": pkg.install_path,

                "executables": pkg.executables,
                "libraries": pkg.libraries,

                "run_depends": pkg.run_depends,

                "has_plugins": pkg.has_plugins,
                "has_msg_defs": pkg.has_msg_defs,

                "discovery_method": pkg.discovery_method,
            })

        logger.info(
            "install metadata 수집 완료 (%d개)",
            len(result)
        )

        return result

    # ------------------------------------------------------------------
    # rosdep
    # ------------------------------------------------------------------

    def collect_rosdep_metadata(
        self,
        packages: list[dict]
    ) -> dict:

        logger.info("rosdep mapping 시작")

        all_rosdep_keys = set()

        for pkg in packages:

            for dep in pkg["rosdep"]:

                all_rosdep_keys.add(dep)

        resolved = resolve_rosdeps(
            rosdep_keys=list(all_rosdep_keys),

            base_yaml=self.rosdep_base_yaml,

            python_yaml=self.rosdep_python_yaml,
        )

        logger.info(
            "rosdep mapping 완료 (%d개)",
            len(resolved)
        )

        return resolved

    # ------------------------------------------------------------------
    # merge
    # ------------------------------------------------------------------

    def merge_results(
        self,
        packages: list[dict],
        installed: list[dict],
        resolved: dict,
    ) -> dict:

        logger.info("metadata 통합 시작")

        install_map = {
            pkg["name"]: pkg
            for pkg in installed
        }

        merged_packages = []

        for pkg in packages:

            pkg_name = pkg["name"]

            install_info = install_map.get(pkg_name, {})

            merged_packages.append({

                "name": pkg_name,

                "depends": pkg["depends"],

                "rosdep": pkg["rosdep"],

                "resolved": {
                    dep: resolved.get(dep, {})
                    for dep in pkg["rosdep"]
                },

                "installed": bool(install_info),

                "install_metadata": install_info,
            })

        final_result = {
            "workspace": str(self.workspace_src),
            "install_dir": str(self.install_dir),
            "package_count": len(merged_packages),
            "packages": merged_packages,
        }

        logger.info("metadata 통합 완료")

        return final_result

    # ------------------------------------------------------------------
    # save
    # ------------------------------------------------------------------

    def save_json(
        self,
        data: dict,
        output_path: str | Path
    ):

        output_path = Path(output_path)

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with open(output_path, "w", encoding="utf-8") as f:

            json.dump(
                data,
                f,
                indent=2,
                ensure_ascii=False
            )

        logger.info("JSON 저장 완료: %s", output_path)


# ----------------------------------------------------------------------
# 단독 실행
# ----------------------------------------------------------------------

if __name__ == "__main__":

    service = CollectorService(
        workspace_src="~/ros2_ws/src",

        install_dir="~/ros2_ws/install",

        rosdep_base_yaml="rosdep/base.yaml",

        rosdep_python_yaml="rosdep/python.yaml",
    )

    result = service.collect_all_metadata()

    service.save_json(
        result,
        "output/stage1_metadata.json"
    )

    print(json.dumps(
        result,
        indent=2,
        ensure_ascii=False
    ))
