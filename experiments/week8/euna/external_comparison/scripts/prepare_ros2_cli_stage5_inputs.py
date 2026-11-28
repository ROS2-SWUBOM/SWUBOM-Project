import json
from pathlib import Path

ROOT = Path(
    "experiments/week8/euna/external_comparison/results/ros2_cli"
)

VERSIONS = {
    "demo_nodes_cpp": "0.20.10",
    "demo_nodes_py": "0.20.10",
    "examples_rclpy_minimal_action_server": "0.15.5",
    "external_experiment": "0.0.0",
}

CASES = {
    "R1": ("topic", "/chatter"),
    "R2": ("service", "/add_two_ints"),
    "R3": ("action", "/fibonacci"),
}

SURFACE_FIELDS = [
    "executables",
    "libraries",
    "launch_files",
    "plugin_xml_files",
    "plugin_libraries",
    "python_files",
]


def save(path, data):
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


for case, (kind, interface) in CASES.items():
    directory = ROOT / case
    graph = json.loads(
        (directory / "runtime_graph.json").read_text()
    )

    names = sorted({
        node["package"] for node in graph["nodes"]
    })

    packages = []

    for name in names:
        packages.append({
            "name": name,
            "version": VERSIONS[name],
            "ecosystem": "ros",
            "runtime_surface": {
                field: [] for field in SURFACE_FIELDS
            },
        })

    inputs = directory / "stage5_inputs"
    inputs.mkdir(parents=True, exist_ok=False)

    save(inputs / "stage2_metadata.json", {
        "collection_method": "controlled_experiment_fixture",
        "package_count": len(packages),
        "packages": packages,
    })

    save(inputs / "stage4_findings.json", {
        "findings": [],
    })

    save(inputs / "critical_interfaces.yaml", {
        "version": "1.0",
        "profile": f"external_cli_{case}",
        "remapping": {
            "apply": False,
            "match_base_name": False,
        },
        "actuator_nodes": [],
        "interfaces": [{
            "name": interface,
            "kind": kind,
            "criticality": "low",
            "weight": 0.2,
        }],
    })

    save(inputs / "input_description.json", {
        "case": case,
        "purpose": "runtime_relation_preservation",
        "stage2_origin": "minimal_experimental_fixture",
        "stage4_origin": "empty_findings_fixture",
        "runtime_origin": "live_ros2_cli_capture",
        "external_experiment_version": "synthetic_placeholder",
        "critical_interface": "experimental_endpoint_only",
        "security_criticality_validated": False,
        "full_sbom_collection_performed": False,
    })

    print(f"{case}: INPUTS READY")
    print(f"  Packages: {names}")
    print(f"  Interface: {kind}:{interface}")
    print(f"  Findings: 0")

print("ALL INPUTS READY")
