from packageurl import PackageURL


def make_purl(name: str, ecosystem: str, version: str = "") -> str | None:
    if not name or ecosystem == "unknown":
        return None

    if ecosystem == "ros":
        return str(PackageURL(type="ros", name=name, version=version or None))

    if ecosystem == "apt":
        return str(
            PackageURL(
                type="deb",
                namespace="ubuntu",
                name=name,
                version=version or None,
            )
        )

    if ecosystem == "pip":
        return str(PackageURL(type="pypi", name=name, version=version or None))

    return None


def attach_purl(resolved_dep: dict) -> dict:
    result = dict(resolved_dep)
    result["purl"] = make_purl(
        name=result.get("name", ""),
        ecosystem=result.get("ecosystem", "unknown"),
        version=result.get("version", ""),
    )
    return result
