"""Helpers for generating normalized package URLs."""

from __future__ import annotations

_ECOSYSTEM_TO_PURL_TYPE: dict[str, str] = {
    "ros":     "ros",
    "apt":     "deb",
    "pip":     "pypi",
    "unknown": "generic",
}


def build_purl(package_type: str, name: str) -> str:
    return f"pkg:{package_type}/{name}"


def make_purl(name: str, version: str | None = None, ecosystem: str = "ros") -> str:
    """생태계·이름·버전으로 package URL 생성."""
    pkg_type = _ECOSYSTEM_TO_PURL_TYPE.get(ecosystem, "generic")
    if version:
        return f"pkg:{pkg_type}/{name}@{version}"
    return f"pkg:{pkg_type}/{name}"
