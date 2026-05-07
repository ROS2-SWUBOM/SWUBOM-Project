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
            logger.warning("rosdep yaml 없음: %s", path)
            return {}

        with open(path, "r", encoding="utf-8") as f:

            data = yaml.safe_load(f)

        logger.info(
            "rosdep yaml 로드 완료: %s (%d entries)",
            path.name,
            len(data),
        )

        return data

    ))
