"""
ros2_sbom/collectors/rosdep_parser.py

Stage 1 - rosdep metadata resolver

역할
- rosdep key → apt / pip 매핑
- rosdep/base.yaml 파싱
- rosdep/python.yaml 파싱
- Stage 2 이전의 기초 해석 레이어

주의
- 아직 ROS 패키지 여부 판별은 하지 않음
- Unknown 분류는 Stage 2에서 수행
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import yaml


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s"
)

logger = logging.getLogger(__name__)


class RosdepResolver:

    def __init__(
        self,
        base_yaml: str | Path,
        python_yaml: str | Path,
    ):

        self.base_yaml = Path(base_yaml).expanduser()
        self.python_yaml = Path(python_yaml).expanduser()

        self.base_db = self._load_yaml(self.base_yaml)
        self.python_db = self._load_yaml(self.python_yaml)

    # ------------------------------------------------------------------
    # YAML load
    # ------------------------------------------------------------------

    def _load_yaml(self, path: Path) -> dict:

        if not path.exists():

            logger.warning(
                "rosdep yaml 없음: %s",
                path
            )

            return {}

        with open(path, "r", encoding="utf-8") as f:

            data = yaml.safe_load(f)

        if data is None:
            data = {}

        logger.info(
            "rosdep yaml 로드 완료: %s (%d entries)",
            path.name,
            len(data),
        )

        return data

    # ------------------------------------------------------------------
    # resolve single rosdep key
    # ------------------------------------------------------------------

    def resolve_key(
        self,
        rosdep_key: str
    ) -> dict:

        result = {
            "apt": [],
            "pip": [],
            "ros": [],
            "unknown": [],
        }

        # --------------------------------------------------------------
        # apt mapping
        # --------------------------------------------------------------

        if rosdep_key in self.base_db:

            apt_packages = self._extract_apt_packages(
                self.base_db[rosdep_key]
            )

            result["apt"].extend(apt_packages)

        # --------------------------------------------------------------
        # pip mapping
        # --------------------------------------------------------------

        if rosdep_key in self.python_db:

            pip_packages = self._extract_pip_packages(
                self.python_db[rosdep_key]
            )

            result["pip"].extend(pip_packages)

        return result

    # ------------------------------------------------------------------
    # extract apt packages
    # ------------------------------------------------------------------

    def _extract_apt_packages(
        self,
        rule: dict
    ) -> list[str]:

        packages = []

        ubuntu_rule = rule.get("ubuntu")

        if not ubuntu_rule:
            return packages

        # Case 1:
        # ubuntu: [pkg1, pkg2]

        if isinstance(ubuntu_rule, list):

            packages.extend(ubuntu_rule)

        # Case 2:
        # ubuntu:
        #   jammy:
        #     packages: [...]

        elif isinstance(ubuntu_rule, dict):

            for _, distro_rule in ubuntu_rule.items():

                if not isinstance(distro_rule, dict):
                    continue

                distro_packages = distro_rule.get(
                    "packages",
                    []
                )

                packages.extend(distro_packages)

        return sorted(set(packages))

    # ------------------------------------------------------------------
    # extract pip packages
    # ------------------------------------------------------------------

    def _extract_pip_packages(
        self,
        rule: dict
    ) -> list[str]:

        packages = []

        pip_rule = rule.get("pip")

        if not pip_rule:
            return packages

        # Case 1:
        # pip: [pkg1, pkg2]

        if isinstance(pip_rule, list):

            packages.extend(pip_rule)

        # Case 2:
        # pip:
        #   packages: [...]

        elif isinstance(pip_rule, dict):

            packages.extend(
                pip_rule.get(
                    "packages",
                    []
                )
            )

        return sorted(set(packages))

    # ------------------------------------------------------------------
    # bulk resolve
    # ------------------------------------------------------------------

    def resolve_many(
        self,
        rosdep_keys: list[str]
    ) -> dict:

        resolved = {}

        for key in rosdep_keys:

            resolved[key] = self.resolve_key(key)

        logger.info(
            "rosdep resolve 완료 (%d keys)",
            len(resolved),
        )

        return resolved


# ----------------------------------------------------------------------
# external wrapper function
# collector_service.py 에서 직접 사용
# ----------------------------------------------------------------------

def resolve_rosdeps(
    rosdep_keys: list[str],
    base_yaml: str | Path,
    python_yaml: str | Path,
) -> dict:

    resolver = RosdepResolver(
        base_yaml=base_yaml,
        python_yaml=python_yaml,
    )

    return resolver.resolve_many(rosdep_keys)


# ----------------------------------------------------------------------
# standalone test
# ----------------------------------------------------------------------

if __name__ == "__main__":

    resolver = RosdepResolver(
        base_yaml="rosdep/base.yaml",
        python_yaml="rosdep/python.yaml",
    )

    test_keys = [
        "rclcpp",
        "python3-yaml",
        "launch",
    ]

    result = resolver.resolve_many(test_keys)

    print(json.dumps(
        result,
        indent=2,
        ensure_ascii=False
    ))
