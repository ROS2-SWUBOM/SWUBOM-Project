"""
ros2_sbom/collectors/rosdep_parser.py

Stage 1 - rosdep metadata resolver

역할
- rosdep key → apt / pip / ros 매핑
- rosdep/base.yaml 파싱
- rosdep/python.yaml 파싱
- rosdistro_humble.json으로 ROS 패키지 판별
- ROS 패키지는 rosdep CLI로 apt명도 함께 수집 (이종 의존성)
- Stage 2 이전의 기초 해석 레이어

주의
- Unknown 분류는 apt/pip/ros 모두 없을 때
- Stage 2에서 추가 분류 수행
"""

from __future__ import annotations

import json
import logging
import subprocess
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
        ros_json: str | Path | None = None,
        rosdistro: str = "humble",
    ):

        self.base_yaml = Path(base_yaml).expanduser()
        self.python_yaml = Path(python_yaml).expanduser()
        self.rosdistro = rosdistro

        self.base_db = self._load_yaml(self.base_yaml)
        self.python_db = self._load_yaml(self.python_yaml)

        # rosdistro json 로드
        ros_json_path = Path(ros_json) if ros_json else self.base_yaml.parent / "rosdistro_humble.json"
        if ros_json_path.exists():
            with open(ros_json_path) as f:
                self.ros_db = set(json.load(f))
            logger.info(
                "rosdistro json 로드 완료: %s (%d entries)",
                ros_json_path.name,
                len(self.ros_db),
            )
        else:
            self.ros_db = set()
            logger.warning("rosdistro json 없음: %s", ros_json_path)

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
    # rosdep CLI로 apt명 조회 (ROS 패키지 이종 의존성)
    # ------------------------------------------------------------------

    def _resolve_via_cli(self, rosdep_key: str) -> list[str]:

        try:
            out = subprocess.check_output(
                ["rosdep", "resolve", rosdep_key, "--rosdistro", self.rosdistro],
                stderr=subprocess.DEVNULL,
                text=True,
            )
            # 출력 예: "#apt\nros-humble-rclcpp\n"
            lines = [
                l.strip()
                for l in out.strip().splitlines()
                if l.strip() and not l.startswith("#")
            ]
            return lines

        except subprocess.CalledProcessError:
            return []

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
        # apt mapping (base.yaml)
        # --------------------------------------------------------------

        if rosdep_key in self.base_db:

            apt_packages = self._extract_apt_packages(
                self.base_db[rosdep_key]
            )

            result["apt"].extend(apt_packages)

        # --------------------------------------------------------------
        # python.yaml → apt 또는 pip
        # --------------------------------------------------------------

        if rosdep_key in self.python_db:

            rule = self.python_db[rosdep_key]

            # ubuntu 키가 있으면 apt로 추출
            ubuntu_rule = rule.get("ubuntu") if isinstance(rule, dict) else None
            if ubuntu_rule:
                if isinstance(ubuntu_rule, list):
                    result["apt"].extend(ubuntu_rule)
                elif isinstance(ubuntu_rule, dict):
                    for _, distro_rule in ubuntu_rule.items():
                        if isinstance(distro_rule, list):
                            result["apt"].extend(distro_rule)
                        elif isinstance(distro_rule, dict):
                            result["apt"].extend(distro_rule.get("packages", []))

            # pip 키가 있으면 pip로 추출
            pip_packages = self._extract_pip_packages(rule)
            result["pip"].extend(pip_packages)

        # --------------------------------------------------------------
        # ros mapping (rosdistro_humble.json) + CLI로 apt명 수집
        # --------------------------------------------------------------

        if rosdep_key in self.ros_db:
            result["ros"].append(rosdep_key)

            # 이종 의존성: ROS 패키지의 apt 패키지명도 수집
            apt_names = self._resolve_via_cli(rosdep_key)
            for name in apt_names:
                if name not in result["apt"]:
                    result["apt"].append(name)

        # --------------------------------------------------------------
        # unknown
        # --------------------------------------------------------------

        if not result["apt"] and not result["pip"] and not result["ros"]:
            result["unknown"].append(rosdep_key)

        return result

    # ------------------------------------------------------------------
    # extract apt packages (base.yaml)
    # ------------------------------------------------------------------

    def _extract_apt_packages(
        self,
        rule: dict
    ) -> list[str]:

        packages = []

        ubuntu_rule = rule.get("ubuntu")

        if not ubuntu_rule:
            return packages

        # Case 1: ubuntu: [pkg1, pkg2]
        if isinstance(ubuntu_rule, list):
            packages.extend(ubuntu_rule)

        # Case 2: ubuntu: {'*': [...], 'jammy': [...], ...}
        elif isinstance(ubuntu_rule, dict):
            for distro, distro_rule in ubuntu_rule.items():

                # '*': [pkg1, pkg2]
                if isinstance(distro_rule, list):
                    packages.extend(distro_rule)

                # 'jammy': {packages: [...]}
                elif isinstance(distro_rule, dict):
                    packages.extend(distro_rule.get("packages", []))

                # null 케이스 무시

        return sorted(set(packages))

    # ------------------------------------------------------------------
    # extract pip packages (python.yaml)
    # ------------------------------------------------------------------

    def _extract_pip_packages(
        self,
        rule: dict
    ) -> list[str]:

        packages = []

        pip_rule = rule.get("pip")

        if not pip_rule:
            return packages

        # Case 1: pip: [pkg1, pkg2]
        if isinstance(pip_rule, list):
            packages.extend(pip_rule)

        # Case 2: pip: {packages: [...]}
        elif isinstance(pip_rule, dict):
            packages.extend(pip_rule.get("packages", []))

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
        base_yaml="data/base.yaml",
        python_yaml="data/python.yaml",
    )

    test_keys = [
        "rclcpp",
        "python3-yaml",
        "ament_cmake",
        "libssl-dev",
        "behaviortree_cpp_v3",
        "libqt5-core",
        "nlohmann-json-dev",
        "xtensor",
        "xsimd",
    ]

    result = resolver.resolve_many(test_keys)

    print(json.dumps(
        result,
        indent=2,
        ensure_ascii=False
    ))