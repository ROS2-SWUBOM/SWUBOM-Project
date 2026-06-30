"""
ros2_sbom/analyzer/static_evidence_extractor.py

Stage 4 C파트 — 정적 증거 추출기
패키지 dict에서 EvidenceItem 목록을 생성한다.
finding 판단은 하지 않으며, ContextRuleEngine이 evidence를 평가해 FindingReport를 만든다.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from ros2_sbom.models.finding import EvidenceItem


KEYWORD_CATEGORIES: dict[str, list[str]] = {
    "network": [
        "socket",
        "requests",
        "urllib",
        "http.client",
        "paramiko",
        "httpx",
        "aiohttp",
    ],
    "subprocess": [
        "subprocess.Popen",
        "subprocess.run",
        "subprocess.call",
        "os.system",
        "os.popen",
    ],
    "obfuscation": [
        "base64.b64decode",
        "base64.b64encode",
        "eval(",
        "exec(",
        "__import__",
    ],
}

LAUNCH_SUSPICIOUS_PATTERNS = [
    r"ExecuteProcess\s*\(",
    r"subprocess\s*\.",
    r"os\.system\s*\(",
]


class StaticEvidenceExtractor:
    def extract(self, pkg: dict[str, Any]) -> list[EvidenceItem]:
        evidence: list[EvidenceItem] = []
        evidence.extend(self._scan_python_files(pkg))
        evidence.extend(self._scan_launch_files(pkg))
        evidence.extend(self._check_plugin_xml_paths(pkg))
        evidence.extend(self._check_native_extensions(pkg))
        return evidence

    # ------------------------------------------------------------------
    # Python 파일 키워드 스캔
    # ------------------------------------------------------------------

    def _scan_python_files(self, pkg: dict[str, Any]) -> list[EvidenceItem]:
        evidence: list[EvidenceItem] = []
        python_files: list[str] = pkg.get("runtime_surface", {}).get("python_files", [])

        for filepath in python_files:
            path = _resolve_surface_path(pkg, filepath)
            if not path.exists() or path.suffix == ".so":
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue

            if "exec(" in text and "base64.b64decode" in text:
                evidence.append(EvidenceItem(
                    kind="decode_exec",
                    source=f"{filepath}:1",
                    detail="base64 decode result is passed to exec",
                    confidence=0.9,
                ))

            for category, keywords in KEYWORD_CATEGORIES.items():
                for keyword in keywords:
                    for lineno, line in enumerate(text.splitlines(), start=1):
                        if keyword in line:
                            evidence.append(EvidenceItem(
                                kind="keyword_match",
                                source=f"{filepath}:{lineno}",
                                detail=f"category={category} keyword={keyword}",
                                confidence=0.8,
                            ))

        return evidence

    # ------------------------------------------------------------------
    # Launch 파일 의심 패턴 스캔
    # ------------------------------------------------------------------

    def _scan_launch_files(self, pkg: dict[str, Any]) -> list[EvidenceItem]:
        evidence: list[EvidenceItem] = []
        launch_files: list[str] = pkg.get("runtime_surface", {}).get("launch_files", [])
        compiled = [(p, re.compile(p)) for p in LAUNCH_SUSPICIOUS_PATTERNS]

        for filepath in launch_files:
            path = _resolve_surface_path(pkg, filepath)
            if not path.exists():
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue

            for pattern_str, pattern in compiled:
                for lineno, line in enumerate(text.splitlines(), start=1):
                    if pattern.search(line):
                        evidence.append(EvidenceItem(
                            kind="launch_pattern",
                            source=f"{filepath}:{lineno}",
                            detail=f"pattern={pattern_str}",
                            confidence=0.75,
                        ))

        return evidence

    # ------------------------------------------------------------------
    # Plugin XML declared path vs 실제 runtime libraries 비교
    # ------------------------------------------------------------------

    def _check_plugin_xml_paths(self, pkg: dict[str, Any]) -> list[EvidenceItem]:
        evidence: list[EvidenceItem] = []
        rs = pkg.get("runtime_surface", {})
        pkg_name: str = pkg.get("name", "")
        # stage2가 워크스페이스 전체 plugin XML을 모든 패키지에 공유하는 문제 방지:
        # 경로에 패키지 이름이 포함된 XML만 검사한다.
        plugin_xml_files: list[str] = [
            x for x in rs.get("plugin_xml_files", [])
            if pkg_name and pkg_name in x
        ]
        runtime_libs: list[str] = rs.get("libraries", [])

        # runtime library 이름 집합 (lib 접두사 제거, .so 제거)
        runtime_lib_stems: set[str] = set()
        for lib_path in runtime_libs:
            stem = Path(lib_path).stem  # e.g. "libamcl_core"
            runtime_lib_stems.add(stem)
            if stem.startswith("lib"):
                runtime_lib_stems.add(stem[3:])  # "amcl_core"

        for xml_path in plugin_xml_files:
            path = _resolve_surface_path(pkg, xml_path)
            if not path.exists():
                continue
            declared = self._parse_plugin_library_paths(path)
            for lib_name in declared:
                normalized = lib_name.lstrip("/").split("/")[-1]
                if normalized.startswith("lib"):
                    normalized_bare = normalized[3:]
                else:
                    normalized_bare = normalized

                matched = (
                    normalized in runtime_lib_stems
                    or normalized_bare in runtime_lib_stems
                    or any(normalized_bare in s for s in runtime_lib_stems)
                )
                if not matched:
                    evidence.append(EvidenceItem(
                        kind="path_mismatch",
                        source=str(xml_path),
                        detail=f"declared={lib_name} not found in runtime libraries",
                        confidence=0.85,
                    ))

        return evidence

    def _parse_plugin_library_paths(self, xml_path: Path) -> list[str]:
        try:
            tree = ElementTree.parse(xml_path)
            root = tree.getroot()
        except ElementTree.ParseError:
            return []

        paths: list[str] = []
        # <library path="..."> (root-level or nested under <class_libraries>)
        for lib in root.iter("library"):
            path_attr = lib.get("path")
            if path_attr:
                paths.append(path_attr)

        return paths

    # ------------------------------------------------------------------
    # Python 경로 목록에서 .so 탐지
    # ------------------------------------------------------------------

    def _check_native_extensions(self, pkg: dict[str, Any]) -> list[EvidenceItem]:
        evidence: list[EvidenceItem] = []
        python_files: list[str] = pkg.get("runtime_surface", {}).get("python_files", [])

        for filepath in python_files:
            if filepath.endswith(".so"):
                evidence.append(EvidenceItem(
                    kind="native_extension",
                    source=filepath,
                    detail=f"native .so found in python_files: {Path(filepath).name}",
                    confidence=0.9,
                ))

        return evidence


def _resolve_surface_path(pkg: dict[str, Any], filepath: Any) -> Path:
    path = Path(str(filepath)).expanduser()
    if path.is_absolute():
        return path

    install_metadata = pkg.get("install_metadata", {}) or {}
    roots = [
        install_metadata.get("install_path"),
        pkg.get("install_path"),
        pkg.get("path"),
    ]
    for root in roots:
        if not root:
            continue
        candidate = Path(str(root)).expanduser() / path
        if candidate.exists():
            return candidate

    return path
