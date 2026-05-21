"""
ros2_sbom/collectors/collector_service.py

Stage 1 - Collector Orchestrator
Stage 2 - Security Metadata Integration

역할
- package.xml 메타데이터 수집
- install/ 실제 설치 상태 수집
- rosdep 매핑 결과 통합
- runtime surface / hash evidence / security status 통합
- 최종 metadata JSON 생성
"""

from __future__ import annotations

import importlib
import json
import logging
from dataclasses import asdict, is_dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

# collectors
from ros2_sbom.collectors.package_parser import (
    parse_workspace,
    to_dict,
)

from ros2_sbom.collectors.install_collector import (
    collect,
)

# rosdep parser
from ros2_sbom.collectors.rosdep_parser import (
    resolve_rosdeps,
)

from ros2_sbom.resolver.security_enricher import SecurityStatusEnricher
from ros2_sbom.resolver.unknown_classifier import (
    build_unknown_package_summary,
    classify_unknown_package,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
)

logger = logging.getLogger(__name__)


class CollectorService:

    def __init__(
        self,
        workspace_src: str | Path,
        install_dir: str | Path,
        rosdep_base_yaml: str | Path,
        rosdep_python_yaml: str | Path,
        enable_security_enrichment: bool = True,
        llm_client: Any | None = None,
    ):

        self.workspace_src = Path(workspace_src).expanduser()
        self.install_dir = Path(install_dir).expanduser()

        self.rosdep_base_yaml = Path(
            rosdep_base_yaml
        ).expanduser()

        self.rosdep_python_yaml = Path(
            rosdep_python_yaml
        ).expanduser()

        self.enable_security_enrichment = enable_security_enrichment
        self.security_enricher = SecurityStatusEnricher()
        self.llm_client = llm_client

    # ------------------------------------------------------------------
    # 전체 파이프라인 실행
    # ------------------------------------------------------------------

    def collect_all_metadata(self) -> dict:

        logger.info("=== Stage 1 Collector 시작 ===")

        # 1. package.xml 파싱
        packages = self.collect_package_metadata()

        # 2. install 상태 수집
        installed = self.collect_install_metadata()

        # 3. rosdep 매핑
        resolved = self.collect_rosdep_metadata(packages)

        # 4. Stage 1 통합
        merged = self.merge_results(
            packages,
            installed,
            resolved,
        )

        # 5. Stage 2 security metadata 통합
        if self.enable_security_enrichment:
            merged = self.attach_security_metadata(merged)

        logger.info("=== Collector 완료 ===")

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
            len(result),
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
            len(result),
        )

        return result

    # ------------------------------------------------------------------
    # rosdep
    # ------------------------------------------------------------------

    def collect_rosdep_metadata(
        self,
        packages: list[dict],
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
            len(resolved),
        )

        return resolved

    # ------------------------------------------------------------------
    # Stage 1 merge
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
    # Stage 2 security integration
    # ------------------------------------------------------------------

    def attach_security_metadata(
        self,
        data: dict,
    ) -> dict:

        logger.info("security metadata 통합 시작")

        for pkg_data in data.get("packages", []):

            pkg_obj = self._build_package_object(pkg_data)

            self._attach_runtime_surface(pkg_obj)
            self._attach_file_hashes(pkg_obj)

            status = self.security_enricher.enrich_security_status(pkg_obj)

            if getattr(pkg_obj, "ecosystem", "unknown") == "unknown":
                llm_result = classify_unknown_package(
                    build_unknown_package_summary(pkg_obj),
                    client=self.llm_client,
                )
                status.llm_classification = llm_result.classification
                status.llm_confidence = llm_result.confidence

            pkg_data["runtime_surface"] = self._to_dict(
                getattr(pkg_obj, "runtime_surface", None)
            )
            pkg_data["file_hashes"] = [
                self._to_dict(entry)
                for entry in getattr(pkg_obj, "file_hashes", []) or []
            ]
            pkg_data["security_status"] = self._to_dict(status)

        logger.info("security metadata 통합 완료")

        return data

    def _build_package_object(
        self,
        pkg_data: dict,
    ) -> SimpleNamespace:

        install_metadata = pkg_data.get("install_metadata", {}) or {}

        ecosystem = self._infer_ecosystem(pkg_data)

        return SimpleNamespace(
            name=pkg_data.get("name"),
            version=install_metadata.get("version"),
            ecosystem=ecosystem,

            depends=pkg_data.get("depends", []),
            rosdep=pkg_data.get("rosdep", []),
            resolved=pkg_data.get("resolved", {}),

            installed=pkg_data.get("installed", False),
            install_metadata=install_metadata,
            install_path=install_metadata.get("install_path"),
            install_prefix=install_metadata.get("install_path"),

            baseline=pkg_data.get("baseline"),
            runtime_surface=None,
            file_hashes=[],
            security_status=None,
        )

    def _infer_ecosystem(
        self,
        pkg_data: dict,
    ) -> str:

        resolved = pkg_data.get("resolved", {}) or {}

        for value in resolved.values():

            if not value:
                continue

            if value.get("apt"):
                return "apt"

            if value.get("pip"):
                return "pip"

        if pkg_data.get("installed"):
            return "local"

        return "unknown"

    def _attach_runtime_surface(
        self,
        pkg_obj: SimpleNamespace,
    ) -> None:

        collector = self._load_collector_module(
            "ros2_sbom.collectors.runtime_surface_collector"
        )

        if collector is None:
            return

        result = self._call_first(
            collector,
            (
                "collect",
                "collect_runtime_surface",
            ),
            pkg_obj,
        )

        if result is not None:
            pkg_obj.runtime_surface = result

    def _attach_file_hashes(
        self,
        pkg_obj: SimpleNamespace,
    ) -> None:

        collector = self._load_collector_module(
            "ros2_sbom.collectors.hash_collector"
        )

        if collector is None:
            return

        result = self._call_first(
            collector,
            (
                "collect",
                "collect_hashes",
                "collect_file_hashes",
            ),
            pkg_obj,
        )

        if result is not None:
            pkg_obj.file_hashes = result

    def _load_collector_module(
        self,
        module_name: str,
    ) -> Any | None:

        try:
            return importlib.import_module(module_name)
        except ImportError as exc:
            logger.warning(
                "collector module 로드 실패: %s (%s)",
                module_name,
                exc,
            )
            return None

    def _call_first(
        self,
        target: Any,
        names: tuple[str, ...],
        *args: Any,
    ) -> Any:

        for name in names:

            method = getattr(target, name, None)

            if callable(method):
                return method(*args)

        return None

    def _to_dict(
        self,
        value: Any,
    ) -> Any:

        if value is None:
            return None

        if is_dataclass(value):
            return asdict(value)

        if hasattr(value, "to_dict"):
            return value.to_dict()

        if isinstance(value, list):
            return [
                self._to_dict(item)
                for item in value
            ]

        if isinstance(value, dict):
            return {
                key: self._to_dict(item)
                for key, item in value.items()
            }

        if hasattr(value, "__dict__"):
            return {
                key: self._to_dict(item)
                for key, item in vars(value).items()
                if not key.startswith("_")
            }

        return value

    # ------------------------------------------------------------------
    # save
    # ------------------------------------------------------------------

    def save_json(
        self,
        data: dict,
        output_path: str | Path,
    ):

        output_path = Path(output_path)

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with open(output_path, "w", encoding="utf-8") as f:

            json.dump(
                data,
                f,
                indent=2,
                ensure_ascii=False,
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
        "output/stage1_metadata.json",
    )

    print(json.dumps(
        result,
        indent=2,
        ensure_ascii=False,
    ))