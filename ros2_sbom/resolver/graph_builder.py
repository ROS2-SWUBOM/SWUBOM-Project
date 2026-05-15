"""Build dependency graph edges from Stage 1/Stage 2 package metadata."""


def build_dep_graph(packages: list[dict]) -> dict[str, list[str]]:
    graph = {}

    for pkg in packages:
        name = pkg["name"]
        exec_deps = _get_exec_dep_names(pkg)
        graph[name] = exec_deps

    return graph


def build_dependency_edges(packages: list[dict]) -> list[dict]:
    edges = []

    for pkg in packages:
        source = pkg["name"]

        for dep_name in _get_exec_dep_names(pkg):
            resolved = _find_resolved_dep(pkg, dep_name)

            edges.append({
                "source": source,
                "target": resolved.get("name", dep_name),
                "type": resolved.get("ecosystem", "unknown"),
                "purl": resolved.get("purl"),
            })

    return edges


def _get_exec_dep_names(pkg: dict) -> list[str]:
    depends = pkg.get("depends", {})

    exec_deps = depends.get("exec", [])
    result = []

    for dep in exec_deps:
        if isinstance(dep, dict):
            result.append(dep["name"])
        else:
            result.append(dep.name)

    return result


def _find_resolved_dep(pkg: dict, dep_name: str) -> dict:
    for dep in pkg.get("resolved_deps", []):
        if dep.get("key") == dep_name or dep.get("name") == dep_name:
            return dep

    return {
        "key": dep_name,
        "name": dep_name,
        "ecosystem": "unknown",
        "purl": None,
    }
