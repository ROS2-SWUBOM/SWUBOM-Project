from __future__ import annotations

from typing import Any

from ros2_sbom.resolver.purl import make_purl


def build_purl(
    name: str,
    version: str | None = None,
    ecosystem: str | None = None,
) -> str | None:
    return make_purl(
        name=name,
        ecosystem=ecosystem or "unknown",
        version=version or "",
    )


def infer_ecosystem(pkg: Any, baseline: Any | None = None) -> str:
    explicit = _normalize(_get_attr(pkg, "ecosystem"))
    if explicit and explicit != "unknown":
        return explicit

    metadata = _mapping(_get_attr(baseline, "metadata"))
    manager = _normalize(metadata.get("package_manager"))
    if manager in {"apt", "dpkg", "debian"}:
        return "apt"

    if _get_attr(baseline, "baseline_available") is True:
        return "apt"

    install_source = _normalize(_get_attr(pkg, "install_source", "baseline_source"))
    if install_source in {"pip", "pypi", "python"}:
        return "pypi"

    if _get_attr(pkg, "rosdep") or _get_attr(pkg, "depends") or _get_attr(pkg, "name"):
        return "ros"

    return "unknown"


def infer_version(pkg: Any, baseline: Any | None = None) -> str | None:
    version = _get_attr(pkg, "version")
    if version not in (None, ""):
        return str(version)

    version = _get_attr(baseline, "version")
    if version not in (None, ""):
        return str(version)

    return None


def attach_resolved_metadata(pkg: Any, baseline: Any | None = None) -> dict[str, Any]:
    ecosystem = infer_ecosystem(pkg, baseline)
    version = infer_version(pkg, baseline)
    name = _resolved_package_name(pkg, baseline, ecosystem)
    purl = _get_attr(pkg, "purl") or build_purl(name, version, ecosystem)

    resolved = {
        "name": name,
        "version": version or "",
        "ecosystem": ecosystem,
        "purl": purl,
    }

    if isinstance(pkg, dict):
        pkg.setdefault("version", resolved["version"])

        if not pkg.get("ecosystem") or _normalize(pkg.get("ecosystem")) == "unknown":
            pkg["ecosystem"] = resolved["ecosystem"]

        if purl:
            pkg.setdefault("purl", purl)

        pkg.setdefault("resolved", resolved)
        enrich_dependency_purls(pkg)
        return resolved

    if not getattr(pkg, "version", None):
        setattr(pkg, "version", resolved["version"])

    if not getattr(pkg, "ecosystem", None) or _normalize(getattr(pkg, "ecosystem", None)) == "unknown":
        setattr(pkg, "ecosystem", resolved["ecosystem"])

    if purl and not getattr(pkg, "purl", None):
        setattr(pkg, "purl", purl)

    if not getattr(pkg, "resolved", None):
        setattr(pkg, "resolved", resolved)

    enrich_dependency_purls(pkg)
    return resolved


def enrich_dependency_purls(pkg: Any) -> None:
    for dep in _iter_dependency_dicts(pkg):
        if dep.get("purl"):
            continue

        name = dep.get("name") or dep.get("package") or dep.get("package_name")
        ecosystem = dep.get("ecosystem") or dep.get("kind") or dep.get("type") or dep.get("source")
        version = dep.get("version")

        purl = build_purl(
            name=str(name or ""),
            version=str(version) if version else None,
            ecosystem=str(ecosystem or ""),
        )
        if purl:
            dep["purl"] = purl


def _iter_dependency_dicts(pkg: Any) -> list[dict[str, Any]]:
    values: list[dict[str, Any]] = []

    for field in ("depends", "resolved_deps", "classified_deps"):
        for item in _flatten(_get_attr(pkg, field)):
            if isinstance(item, dict):
                values.append(item)

    return values


def _flatten(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, dict):
        values: list[Any] = []
        for item in value.values():
            values.extend(_flatten(item))
        return values
    if isinstance(value, (list, tuple, set)):
        return list(value)
    return [value]


def _get_attr(value: Any, *names: str) -> Any:
    if value is None:
        return None

    if isinstance(value, dict):
        for name in names:
            if name in value:
                return value[name]
        return None

    for name in names:
        attr = getattr(value, name, None)
        if attr is not None:
            return attr

    return None


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _normalize(value: Any) -> str:
    return str(value or "").strip().lower().replace("-", "_")

def _resolved_package_name(pkg: Any, baseline: Any | None, ecosystem: str) -> str:
    pkg_name = str(_get_attr(pkg, "name", "package_name") or "")
    baseline_name = str(_get_attr(baseline, "package_name") or "")

    if _normalize(ecosystem) in {"apt", "debian", "deb", "dpkg", "ros", "ros_apt"} and baseline_name:
        return baseline_name

    return pkg_name or baseline_name