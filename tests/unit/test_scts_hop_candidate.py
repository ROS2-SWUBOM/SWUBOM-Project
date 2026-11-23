from ros2_sbom.models.impact import ImpactFactor


def candidate_dependency_hops(edges):
    return sum(
        (
            edge.get("kind")
            if isinstance(edge, dict)
            else getattr(edge, "kind", None)
        ) == "dependency_used_by"
        for edge in edges
    )


def test_direct_package_has_zero_hops():
    edges = [
        {"kind": "finding_affects_package"},
        {"kind": "package_has_executable"},
    ]

    assert candidate_dependency_hops(edges) == 0


def test_single_dependency_has_one_hop():
    edges = [
        {"kind": "finding_affects_dependency"},
        {"kind": "dependency_used_by"},
        {"kind": "package_has_executable"},
    ]

    assert candidate_dependency_hops(edges) == 1


def test_two_dependency_transitions_have_two_hops():
    edges = [
        {"kind": "finding_affects_dependency"},
        {"kind": "dependency_used_by"},
        {"kind": "dependency_used_by"},
    ]

    assert candidate_dependency_hops(edges) == 2


def test_v21_single_dependency_hop():
    edges = [
        {"kind": "finding_affects_dependency"},
        {"kind": "dependency_used_by"},
        {"kind": "package_has_executable"},
    ]

    assert ImpactFactor.dependency_hops(edges) == 1
    assert candidate_dependency_hops(edges) == 1


def test_candidate_hop_decay():
    hops = candidate_dependency_hops([
        {"kind": "finding_affects_dependency"},
        {"kind": "dependency_used_by"},
    ])

    assert ImpactFactor.hop_decay_value(hops) == 0.5
