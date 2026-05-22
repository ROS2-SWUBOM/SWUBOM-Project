"""
ros2_sbom/collectors/collector_service.py
FIXED + STABLE VERSION
"""

from __future__ import annotations

import importlib
import json
import logging
from dataclasses import asdict, is_dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from ros2_sbom.collectors.package_parser import parse_workspace, to_dict
from ros2_sbom.collectors.install_collector import collect
from ros2_sbom.collectors.rosdep_parser import resolve_rosdeps

from ros2_sbom.resolver.security_enricher import SecurityStatusEnricher
from ros2_sbom.resolver.unknown_classifier import (
    build_unknown_package_summary,
    classify_unknown_package,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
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

        self.rosdep_base_yaml = Path(rosdep_base_yaml).expanduser()
        self.rosdep_python_yaml = Path(rosdep_python_yaml).expanduser()

        self.enable_security_enrichment = enable_security_enrichment
        self.security_enricher = SecurityStatusEnricher()
        self.llm_client = llm_client

    # =========================================================
    # MAIN PIPELINE
    # =========================================================

    def collect_all_metadata(self) -> dict:
        logger.info("=== Stage 1 Collector 시작 ===")

        packages = self.collect_package_metadata()
        installed = self.collect_install_metadata()
        resolved = self.collect_rosdep_metadata(packages)

        merged = self.merge_results(packages, installed, resolved)

        if self.enable_security_enrichment:
            merged = self.attach_security_metadata(merged)

        logger.info("=== Collector 완료 ===")
        return merged

    # =========================================================
    # PACKAGE PARSE
    # =========================================================

    def collect_package_metadata(self) -> list[dict]:
        logger.info("package.xml 파싱 시작")

        parsed = parse_workspace(self.workspace_src)
        result = [to_dict(p) for p in parsed]

        logger.info("package.xml 파싱 완료 (%d개)", len(result))
        return result

    # =========================================================
    # INSTALL COLLECT
    # =========================================================

    def collect_install_metadata(self) -> list[dict]:
        logger.info("install metadata 수집 시작")

        installed_packages = collect(self.install_dir)
        result = []

        for pkg in installed_packages:
            result.append({
                "name": pkg.name,
                "version": pkg.version,
                "install_path": str(Path(pkg.install_path).expanduser().resolve()),
                "executables": pkg.executables,
                "libraries": pkg.libraries,
                "run_depends": pkg.run_depends,
                "has_plugins": pkg.has_plugins,
                "has_msg_defs": pkg.has_msg_defs,
                "discovery_method": pkg.discovery_method,
            })

        logger.info("install metadata 수집 완료 (%d개)", len(result))
        return result

    # =========================================================
    # ROSDEP
    # =========================================================

    def collect_rosdep_metadata(self, packages: list[dict]) -> dict:
        logger.info("rosdep mapping 시작")

        keys = set()
        for pkg in packages:
            for dep in pkg.get("rosdep", []):
                keys.add(dep)

        resolved = resolve_rosdeps(
            rosdep_keys=list(keys),
            base_yaml=self.rosdep_base_yaml,
            python_yaml=self.rosdep_python_yaml,
        )

        logger.info("rosdep mapping 완료 (%d개)", len(resolved))
        return resolved

    # =========================================================
    # MERGE
    # =========================================================

    def merge_results(
        self,
        packages: list[dict],
        installed: list[dict],
        resolved: dict,
    ) -> dict:

        logger.info("metadata 통합 시작")

        install_map = {p["name"]: p for p in installed}
        merged = []

        for pkg in packages:
            name = pkg["name"]
            install_info = install_map.get(name, {})

            merged.append({
                "name": name,
                "depends": pkg.get("depends", []),
                "rosdep": pkg.get("rosdep", []),

                "resolved": {
                    dep: resolved.get(dep, {})
                    for dep in pkg.get("rosdep", [])
                },

                "installed": bool(install_info),
                "install_metadata": install_info,
            })

        return {
            "workspace": str(self.workspace_src),
            "install_dir": str(self.install_dir),
            "package_count": len(merged),
            "packages": merged,
        }

    # =========================================================
    # 🔥 FIXED SECURITY PIPELINE (missing function fix)
    # =========================================================

    def attach_security_metadata(self, data: dict) -> dict:
        logger.info("security metadata 통합 시작")

        for pkg_data in data.get("packages", []):
            pkg_obj = self._build_package_object(pkg_data)

            # runtime surface + hash
            self._attach_runtime_surface(pkg_obj)
            self._attach_file_hashes(pkg_obj)

            status = self.security_enricher.enrich_security_status(pkg_obj)

            # unknown package LLM classification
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
                self._to_dict(h) for h in getattr(pkg_obj, "file_hashes", []) or []
            ]

            pkg_data["security_status"] = self._to_dict(status)

        logger.info("security metadata 통합 완료")
        return data

    # =========================================================
    # OBJECT BUILDER
    # =========================================================

    def _build_package_object(self, pkg_data: dict) -> SimpleNamespace:
        install = pkg_data.get("install_metadata", {}) or {}

        return SimpleNamespace(
            name=pkg_data.get("name"),
            version=install.get("version"),
            ecosystem="unknown",

            depends=pkg_data.get("depends", []),
            rosdep=pkg_data.get("rosdep", []),
            resolved=pkg_data.get("resolved", {}),

            installed=pkg_data.get("installed", False),
            install_metadata=install,

            install_path=install.get("install_path"),
            install_prefix=install.get("install_path"),

            runtime_surface=None,
            file_hashes=[],
        )

    # =========================================================
    # 🔥 FIXED runtime_surface CALL (correct signature)
    # =========================================================

    def _attach_runtime_surface(self, pkg_obj: SimpleNamespace) -> None:
        try:
            mod = importlib.import_module(
                "ros2_sbom.collectors.runtime_surface_collector"
            )

            fn = getattr(mod, "collect_runtime_surface", None)
            if not callable(fn):
                return

            # IMPORTANT FIX:
            # runtime_surface_collector expects:
            # collect_runtime_surface(install_dir, pkg_name)
            result = fn(self.install_dir, pkg_obj.name)

            pkg_obj.runtime_surface = result

        except Exception as exc:
            logger.warning("runtime surface 실패: %s (%s)", pkg_obj.name, exc)
            pkg_obj.runtime_surface = None

    # =========================================================
    # 🔥 FIXED hash collector CALL
    # =========================================================

    def _attach_file_hashes(self, pkg_obj: SimpleNamespace) -> None:
        if pkg_obj.runtime_surface is None:
            pkg_obj.file_hashes = []
            return

        try:
            mod = importlib.import_module(
                "ros2_sbom.collectors.hash_collector"
            )

            fn = getattr(mod, "collect_file_hashes", None)
            if not callable(fn):
                return

            pkg_obj.file_hashes = fn(
                self.install_dir,
                pkg_obj.runtime_surface,
                None,
                None,
            ) or []

        except Exception as exc:
            logger.warning("file hash 실패: %s (%s)", pkg_obj.name, exc)
            pkg_obj.file_hashes = []

    # =========================================================
    # HELPERS
    # =========================================================

    def _to_dict(self, v):
        if v is None:
            return None
        if is_dataclass(v):
            return asdict(v)
        if hasattr(v, "__dict__"):
            return dict(v.__dict__)
        return v

    def save_json(self, data: dict, output_path: str | Path):
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)