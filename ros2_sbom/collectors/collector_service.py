"""Stage 1 + Stage 2 orchestrator for the SBOM pipeline.

Coordinates package metadata collection (package.xml parsing, install/
directory scan, rosdep resolution, runtime surface, file hashes) and
runs Stage 2 enrichment in the same pass (Algorithm 1 dependency
classification, purl generation, LLM re-classification for unknown
packages).

Stage: 1 + 2 (metadata collection and Algorithm 1 orchestration)
Depends on:
    - ros2_sbom.collectors.package_parser
    - ros2_sbom.collectors.install_collector
    - ros2_sbom.collectors.rosdep_parser
    - ros2_sbom.collectors.runtime_surface_collector
    - ros2_sbom.collectors.hash_collector
    - ros2_sbom.resolver.purl (Stage 2 purl enrichment)
    - ros2_sbom.resolver.security_enricher
    - ros2_sbom.resolver.unknown_classifier (Stage 2 LLM classification)
Called by:
    - scripts/run_stage1.py
"""

from __future__ import annotations

import importlib
import json
import logging
from dataclasses import asdict, is_dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterable

from ros2_sbom.resolver.purl import enrich_stage2_purls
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
        workspace_src: str | Path | None = None,
        install_dir: str | Path | None = None,
        rosdep_base_yaml: str | Path | None = None,
        rosdep_python_yaml: str | Path | None = None,
        enable_security_enrichment: bool = True,
        baseline_collector: Any | None = None,
        runtime_surface_collector: Any | None = None,
        hash_collector: Any | None = None,
        security_enricher: SecurityStatusEnricher | None = None,
        llm_client: Any | None = None,
        write_baseline: bool = False,
    ) -> None:
        self.workspace_src = Path(workspace_src).expanduser() if workspace_src is not None else None
        self.install_dir = Path(install_dir).expanduser() if install_dir is not None else None
        self.rosdep_base_yaml = Path(rosdep_base_yaml).expanduser() if rosdep_base_yaml is not None else None
        self.rosdep_python_yaml = Path(rosdep_python_yaml).expanduser() if rosdep_python_yaml is not None else None
        self.enable_security_enrichment = enable_security_enrichment

        self.baseline_collector = baseline_collector or self._load_default_collector(
            "ros2_sbom.collectors.baseline_collector",
            "BaselineCollector",
        )
        self.runtime_surface_collector = runtime_surface_collector or self._load_default_collector(
            "ros2_sbom.collectors.runtime_surface_collector",
            "RuntimeSurfaceCollector",
        )
        self.hash_collector = hash_collector or self._load_default_collector(
            "ros2_sbom.collectors.hash_collector",
            "HashCollector",
        )
        self.security_enricher = security_enricher or SecurityStatusEnricher()
        self.llm_client = llm_client
        self.write_baseline = write_baseline

    def collect_all_metadata(self) -> dict[str, Any]:
        if self.workspace_src is None:
            raise ValueError("workspace_src is required for collect_all_metadata().")
        if self.install_dir is None:
            raise ValueError("install_dir is required for collect_all_metadata().")
        if self.rosdep_base_yaml is None or self.rosdep_python_yaml is None:
            raise ValueError("rosdep_base_yaml and rosdep_python_yaml are required.")

        packages = self.collect_package_metadata()
        installed = self.collect_install_metadata()
        resolved = self.collect_rosdep_metadata(packages)

        data = self.merge_results(packages, installed, resolved)
        if self.enable_security_enrichment:
            data = self.attach_security_metadata(data)

        enrich_stage2_purls(data)
        return data

    def collect_package_metadata(self) -> list[dict[str, Any]]:
        module = importlib.import_module("ros2_sbom.collectors.package_parser")
        parse_workspace = getattr(module, "parse_workspace")
        to_dict = getattr(module, "to_dict")

        parsed = parse_workspace(self.workspace_src)
        return [to_dict(pkg) for pkg in parsed]

    def collect_install_metadata(self) -> list[dict[str, Any]]:
        try:
            module = importlib.import_module("ros2_sbom.collectors.install_collector")
        except ImportError:
            logger.warning("install_collector is missing; install metadata will be empty.")
            return []

        collect = getattr(module, "collect")
        installed_packages = collect(self.install_dir)

        result: list[dict[str, Any]] = []
        for pkg in installed_packages:
            result.append(
                {
                    "name": getattr(pkg, "name", ""),
                    "version": getattr(pkg, "version", ""),
                    "install_path": str(Path(getattr(pkg, "install_path", "")).expanduser()),
                    "executables": getattr(pkg, "executables", []),
                    "libraries": getattr(pkg, "libraries", []),
                    "run_depends": getattr(pkg, "run_depends", []),
                    "has_plugins": getattr(pkg, "has_plugins", False),
                    "has_msg_defs": getattr(pkg, "has_msg_defs", False),
                    "discovery_method": getattr(pkg, "discovery_method", ""),
                }
            )
        return result

    def collect_rosdep_metadata(self, packages: list[dict[str, Any]]) -> dict[str, Any]:
        module = importlib.import_module("ros2_sbom.collectors.rosdep_parser")
        resolve_rosdeps = getattr(module, "resolve_rosdeps")

        keys: set[str] = set()
        for pkg in packages:
            for dep in _list_values(pkg.get("rosdep")):
                keys.add(str(dep))

        return resolve_rosdeps(
            rosdep_keys=sorted(keys),
            base_yaml=self.rosdep_base_yaml,
            python_yaml=self.rosdep_python_yaml,
        )

    def merge_results(
        self,
        packages: list[dict[str, Any]],
        installed: list[dict[str, Any]],
        resolved: dict[str, Any],
    ) -> dict[str, Any]:
        install_map = {pkg.get("name"): pkg for pkg in installed if pkg.get("name")}
        merged: list[dict[str, Any]] = []

        for pkg in packages:
            name = str(pkg.get("name", ""))
            install_info = install_map.get(name, {})
            merged.append(
                {
                    "name": name,
                    "version": install_info.get("version") or pkg.get("version"),
                    "ecosystem": pkg.get("ecosystem") or "ros",
                    "depends": pkg.get("depends", []),
                    "rosdep": pkg.get("rosdep", []),
                    "resolved": {
                        dep: resolved.get(dep, {})
                        for dep in _list_values(pkg.get("rosdep"))
                    },
                    "installed": bool(install_info),
                    "install_metadata": install_info,
                }
            )

        result = {
            "workspace": str(self.workspace_src),
            "install_dir": str(self.install_dir),
            "package_count": len(merged),
            "packages": merged,
        }

        enrich_stage2_purls(result)
        return result

    def attach_security_metadata(self, data: dict[str, Any]) -> dict[str, Any]:
        for pkg_data in data.get("packages", []):
            pkg_obj = self._build_package_object(pkg_data)
            self._attach_runtime_surface(pkg_obj)
            self._attach_file_hashes(pkg_obj)

            status = self.security_enricher.enrich_security_status(pkg_obj)
            if getattr(pkg_obj, "ecosystem", "unknown") == "unknown":
                classification = classify_unknown_package(
                    build_unknown_package_summary(pkg_obj),
                    client=self.llm_client,
                )
                status.llm_classification = classification.classification
                status.llm_confidence = classification.confidence

            pkg_data["runtime_surface"] = self._to_dict(getattr(pkg_obj, "runtime_surface", None))
            pkg_data["file_hashes"] = [
                self._to_dict(item) for item in getattr(pkg_obj, "file_hashes", []) or []
            ]
            pkg_data["security_status"] = self._to_dict(status)

        return data

    def save_json(self, data: dict[str, Any], output_path: str | Path) -> None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def _build_package_object(self, pkg_data: dict[str, Any]) -> SimpleNamespace:
        install = pkg_data.get("install_metadata", {}) or {}
        return SimpleNamespace(
            name=pkg_data.get("name"),
            version=pkg_data.get("version") or install.get("version"),
            ecosystem=pkg_data.get("ecosystem", "unknown"),
            purl=pkg_data.get("purl"),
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

    def _attach_runtime_surface(self, pkg_obj: SimpleNamespace) -> None:
        try:
            module = importlib.import_module("ros2_sbom.collectors.runtime_surface_collector")
            fn = getattr(module, "collect_runtime_surface", None)
            if callable(fn):
                pkg_obj.runtime_surface = fn(self.install_dir, pkg_obj.name)
        except Exception as exc:
            logger.warning("runtime surface failed: %s (%s)", pkg_obj.name, exc)
            pkg_obj.runtime_surface = None

    def _attach_file_hashes(self, pkg_obj: SimpleNamespace) -> None:
        if pkg_obj.runtime_surface is None:
            pkg_obj.file_hashes = []
            return

        # baseline을 실제로 조회해 넘긴다. 기존에는 None이 하드코딩되어
        # load_apt_baseline을 고쳐도 전달되지 않았다.
        baseline_hashes = None
        baseline_source = None
        if self.baseline_collector is not None:
            loader = getattr(self.baseline_collector, "load_baseline_hashes", None)
            if callable(loader):
                try:
                    baseline_hashes = loader(pkg_obj.name)
                except Exception as exc:
                    logger.warning("baseline load failed: %s (%s)", pkg_obj.name, exc)
            if baseline_hashes:
                baseline_source = self.baseline_collector.determine_baseline_source(
                    {"ecosystem": getattr(pkg_obj, "ecosystem", "unknown")}
                )

        try:
            module = importlib.import_module("ros2_sbom.collectors.hash_collector")
            fn = getattr(module, "collect_file_hashes", None)
            if callable(fn):
                pkg_obj.file_hashes = fn(
                    self.install_dir,
                    pkg_obj.runtime_surface,
                    baseline_hashes,
                    baseline_source,
                    package_name=pkg_obj.name,
                ) or []
        except Exception as exc:
            logger.warning("file hash failed: %s (%s)", pkg_obj.name, exc)
            pkg_obj.file_hashes = []

        if getattr(self, "write_baseline", False) and pkg_obj.file_hashes:
            try:
                self.baseline_collector.save_baseline(
                    pkg_name=pkg_obj.name,
                    file_hashes=pkg_obj.file_hashes,
                    install_dir=self.install_dir,
                )
            except Exception as exc:
                logger.warning("baseline save failed: %s (%s)", pkg_obj.name, exc)

    def _load_default_collector(self, module_name: str, class_name: str) -> Any | None:
        try:
            module = importlib.import_module(module_name)
        except ImportError:
            return None

        collector_class = getattr(module, class_name, None)
        if collector_class is not None:
            try:
                return collector_class()
            except TypeError:
                return collector_class

        return module

    def _to_dict(self, value: Any) -> Any:
        if value is None:
            return None
        if is_dataclass(value):
            return asdict(value)
        if hasattr(value, "to_dict"):
            return value.to_dict()
        if hasattr(value, "__dict__"):
            return dict(value.__dict__)
        return value


def _list_values(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple) or isinstance(value, set):
        return list(value)
    return [value]