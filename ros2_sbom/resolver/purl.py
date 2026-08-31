from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any
from urllib.parse import quote


_ECOSYSTEM_TO_TYPE = {
    "apt": "deb",
    "apt_package": "deb",
    "debian": "deb",
    "deb": "deb",
    "dpkg": "deb",
    "ros": "deb",
    "ros_apt": "deb",
    "pip": "pypi",
    "pypi": "pypi",
    "python": "pypi",
}


def make_purl(name: str, ecosystem: str, version: str = "") -> str | None:
    if not name:
        return None

    purl_type = _ECOSYSTEM_TO_TYPE.get(_normalize_ecosystem(ecosystem))
    if not purl_type:
        return None

    normalized_name = _normalize_name(name, purl_type)
    purl = f"pkg:{purl_type}/{_encode(normalized_name)}"
    if version:
        purl += f"@{_encode(str(version))}"
    return purl


def attach_purl(resolved_dep: dict[str, Any]) -> dict[str, Any]:
    result = dict(resolved_dep)
    result["purl"] = make_purl(
        name=str(result.get("name", "")),
        ecosystem=str(result.get("ecosystem", "unknown")),
        version=str(result.get("version", "") or ""),
    )
    return result


def enrich_stage2_purls(stage2_data: dict[str, Any]) -> dict[str, Any]:
    for pkg in stage2_data.get("packages", []):
        if not isinstance(pkg, dict):
            continue
        _enrich_package(pkg)
        _enrich_resolved_dependencies(pkg)
        _enrich_dependency_lists(pkg)
    return stage2_data


def _enrich_package(pkg: dict[str, Any]) -> None:
    install_metadata = _mapping(pkg.get("install_metadata"))
    resolved = pkg.get("resolved") if isinstance(pkg.get("resolved"), dict) else {}

    version = pkg.get("version") or install_metadata.get("version") or resolved.get("version") or ""
    ecosystem = _first_known_ecosystem(
        pkg.get("ecosystem"),
        resolved.get("ecosystem"),
        _infer_package_ecosystem(pkg),
    )
    purl_name = _package_purl_name(pkg, ecosystem)

    if "version" not in pkg:
        pkg["version"] = str(version)

    if "ecosystem" not in pkg or _normalize_ecosystem(pkg.get("ecosystem")) == "unknown":
        pkg["ecosystem"] = ecosystem

    if not pkg.get("purl"):
        purl = make_purl(purl_name, ecosystem, str(version or ""))
        if purl:
            pkg["purl"] = purl

    if isinstance(resolved, dict):
        resolved.setdefault("name", purl_name)
        resolved.setdefault("version", str(version))
        if ecosystem:
            resolved.setdefault("ecosystem", ecosystem)
        if pkg.get("purl"):
            resolved.setdefault("purl", pkg["purl"])
        pkg["resolved"] = resolved


def _enrich_resolved_dependencies(pkg: dict[str, Any]) -> None:
    resolved = pkg.get("resolved")
    if not isinstance(resolved, dict):
        return

    for dep_key, value in list(resolved.items()):
        if dep_key in {"name", "version", "ecosystem", "purl", "architecture"}:
            continue
        if isinstance(value, dict):
            resolved[dep_key] = _enrich_rosdep_result(dep_key, value)


def _enrich_rosdep_result(dep_key: str, result: dict[str, Any]) -> dict[str, Any]:
    enriched = dict(result)
    resolved_packages: list[dict[str, Any]] = []

    for ecosystem in ("apt", "pip", "ros"):
        for entry in _list_values(enriched.get(ecosystem)):
            dep = _dependency_dict(entry, ecosystem, dep_key)
            purl = make_purl(dep["name"], dep["ecosystem"], dep.get("version", ""))
            if purl:
                dep["purl"] = purl
            resolved_packages.append(dep)

    if resolved_packages:
        enriched["resolved_packages"] = resolved_packages
    return enriched


def _enrich_dependency_lists(pkg: dict[str, Any]) -> None:
    for dep in _iter_dependency_dicts(pkg):
        if dep.get("purl"):
            continue
        ecosystem = str(dep.get("ecosystem") or dep.get("kind") or dep.get("type") or dep.get("source") or "")
        purl = make_purl(
            name=str(dep.get("name") or dep.get("package") or dep.get("package_name") or ""),
            ecosystem=ecosystem,
            version=str(dep.get("version") or ""),
        )
        if purl:
            dep["purl"] = purl


def _infer_package_ecosystem(pkg: dict[str, Any]) -> str:
    install_metadata = _mapping(pkg.get("install_metadata"))
    if install_metadata.get("version"):
        return "ros"
    if pkg.get("rosdep") or pkg.get("depends") or pkg.get("name"):
        return "ros"
    return "unknown"


def _first_known_ecosystem(*values: Any) -> str:
    for value in values:
        normalized = _normalize_ecosystem(value)
        if normalized and normalized != "unknown":
            return normalized
    return "unknown"


def _package_purl_name(pkg: dict[str, Any], ecosystem: str) -> str:
    resolved = _mapping(pkg.get("resolved"))
    install_metadata = _mapping(pkg.get("install_metadata"))

    # package_name / apt_name 은 rosdep 이 해석한 데비안 패키지명이므로 그대로 신뢰한다.
    # 반면 name 은 ROS 패키지명(예: nav2_amcl)이며 데비안 패키지명이 아니다.
    # name 을 여기서 반환하면 아래 ros-humble-* 정규화가 실행되지 않아
    # pkg:deb/nav2_amcl 처럼 실재하지 않는 purl 이 생성되고, OSV 조회 키로
    # 무효해진다(ROS 패키지 CVE 미탐의 원인). 따라서 name 은 제외한다.
    for key in ("package_name", "apt_name"):
        value = resolved.get(key) or install_metadata.get(key)
        if value:
            return str(value)

    name = str(pkg.get("name") or "")
    normalized = name.replace("_", "-")

    if _normalize_ecosystem(ecosystem) in {"ros", "apt", "deb", "debian", "dpkg"}:
        if normalized.startswith("ros-humble-"):
            return normalized
        return f"ros-humble-{normalized}"

    return name


def _dependency_dict(entry: Any, ecosystem: str, fallback_name: str) -> dict[str, Any]:
    if isinstance(entry, Mapping):
        dep = dict(entry)
        dep.setdefault("name", fallback_name)
        dep.setdefault("ecosystem", ecosystem)
        return dep

    name, version = _split_version(str(entry))
    dep = {"name": name or fallback_name, "ecosystem": ecosystem}
    if version:
        dep["version"] = version
    return dep


def _split_version(value: str) -> tuple[str, str]:
    if "==" in value:
        name, version = value.split("==", 1)
        return name.strip(), version.strip()
    if "@" in value and not value.startswith("pkg:"):
        name, version = value.rsplit("@", 1)
        return name.strip(), version.strip()
    return value.strip(), ""


def _iter_dependency_dicts(pkg: dict[str, Any]) -> list[dict[str, Any]]:
    values: list[dict[str, Any]] = []
    for field in ("depends", "resolved_deps", "classified_deps"):
        values.extend(item for item in _flatten(pkg.get(field)) if isinstance(item, dict))
    return values


def _flatten(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, Mapping):
        values: list[Any] = []
        for item in value.values():
            values.extend(_flatten(item))
        return values
    if isinstance(value, Iterable) and not isinstance(value, (str, bytes)):
        return list(value)
    return [value]


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _list_values(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _normalize_ecosystem(value: Any) -> str:
    return str(value or "").strip().lower().replace("-", "_")


def _normalize_name(name: str, purl_type: str) -> str:
    text = str(name).strip()
    if purl_type == "pypi":
        return text.lower().replace("_", "-")
    return text


def _encode(value: str) -> str:
    return quote(value, safe=".-_~")