from pathlib import Path
from collections import Counter
import hashlib
import csv
import json
import re

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[2]
SOURCE = PROJECT / "experiments/week7/seyeon/runs"

CONFIG = {
    "E7": {
        "node": "/controller_server",
        "package": "nav2_controller",
        "topic": "/cmd_vel_nav",
        "old": "max_vel_x: 0.26",
        "new": "max_vel_x: 0.078",
        "field": "observed_followpath_max_vel_x",
        "value": 0.078,
    },
    "E13A": {
        "node": "/velocity_smoother",
        "package": "nav2_velocity_smoother",
        "topic": "/cmd_vel",
        "old": "max_velocity: [0.26, 0.0, 1.0]",
        "new": "max_velocity: [0.078, 0.0, 1.0]",
        "field": "observed_max_velocity",
        "value": [0.078, 0.0, 1.0],
    },
    "E13B1": {
        "node": "/velocity_smoother",
        "package": "nav2_velocity_smoother",
        "topic": "/cmd_vel",
        "old": "max_velocity: [0.26, 0.0, 1.0]",
        "new": "max_velocity: [0.078, 0.0, 1.0]",
        "field": "observed_max_velocity",
        "value": None,
    },
    "E14": {
        "node": "/velocity_smoother",
        "package": "nav2_velocity_smoother",
        "topic": "/cmd_vel",
        "old": "smoothing_frequency: 20.0",
        "new": "smoothing_frequency: 10.0",
        "field": "observed_smoothing_frequency",
        "value": 10.0,
    },
}

def load(path):
    return json.loads(path.read_text())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

rows = []

for scenario, cfg in CONFIG.items():
    for run in ["run_01", "run_02", "run_03"]:
        base = SOURCE / scenario / run

        stage4_path = (
            base / "integrity/scan_run/stage4_findings.json"
        )
        applied_path = base / "runtime/applied_config.json"
        graph_path = base / "runtime/runtime_graph.json"
        patch_path = base / "gt/original_vs_observed.patch"
        artifact_path = base / "raw/observed_nav2_params.yaml"

        stage4 = load(stage4_path)
        applied = load(applied_path)
        graph = load(graph_path)
        patch = patch_path.read_text()

        artifact_sha = sha(artifact_path)

        nodes = [
            n for n in graph["nodes"]
            if n["node"] == cfg["node"]
        ]

        raw_node_count = len(nodes)

        nodes = list({
            json.dumps(n, sort_keys=True): n
            for n in nodes
        }.values())

        unique_node_count = len(nodes)

        def record(relation, status, source, detail):
            rows.append({
                "dataset": "week7",
                "scenario": scenario,
                "run": run,
                "relation": relation,
                "expected_node": cfg["node"],
                "expected_package": cfg["package"],
                "expected_topic": cfg["topic"],
                "audit_status": status,
                "source": str(source.relative_to(PROJECT)),
                "source_sha256": sha(source),
                "detail": detail,
                "coverage": graph["capture"]["coverage"],
                "audit_method": "RAW_SOURCE_CHECK",
                "raw_node_count": raw_node_count,
                "unique_node_count": unique_node_count,
                "identity_scope": "NODE_NAME_LEVEL",
                "instance_identity": "NOT_ASSESSED",
                "duplicate_record_status": (
                    "EXACT_DUPLICATE"
                    if raw_node_count > unique_node_count
                    else "NONE"
                ),
            })

        # 1. Finding and artifact hash consistency
        hashes = []

        for finding in stage4["findings"]:
            for evidence in finding.get("evidence", []):
                match = re.search(
                    r"observed_sha256=([a-f0-9]{64})",
                    evidence.get("detail", "")
                )
                if match:
                    hashes.append(match.group(1))

        hash_ok = (
            len(hashes) == 2
            and all(h == artifact_sha for h in hashes)
            and applied.get("target_sha256") == artifact_sha
        )

        record(
            "FINDING_ARTIFACT_HASH",
            "VERIFIED" if hash_ok else "INVALID",
            stage4_path,
            f"artifact_sha256={artifact_sha}; "
            f"stage4_hashes={hashes}; "
            f"applied_hash={applied.get('target_sha256')}"
        )

        # 2. Changed parameter in recorded patch
        removed = [
            x[1:].strip()
            for x in patch.splitlines()
            if x.startswith("-") and not x.startswith("---")
        ]

        added = [
            x[1:].strip()
            for x in patch.splitlines()
            if x.startswith("+") and not x.startswith("+++")
        ]

        patch_ok = (
            cfg["old"] in removed
            and cfg["new"] in added
        )

        record(
            "ARTIFACT_PARAMETER_CHANGE",
            "VERIFIED" if patch_ok else "INVALID",
            patch_path,
            f"removed={removed}; added={added}"
        )

        # 3. Effective parameter file integrity
        files = applied.get("parameter_files", [])
        checks = []

        for item in files:
            p = base / "runtime" / item["copy"]

            checks.append(
                p.is_file() and sha(p) == item["sha256"]
            )

        status = (
            "VERIFIED" if checks and all(checks)
            else "INVALID" if checks
            else "UNKNOWN"
        )

        record(
            "EFFECTIVE_PARAMETER_FILE_HASH",
            status,
            applied_path,
            f"file_checks={checks}"
        )

        # 4. Observed parameter value
        actual = applied.get(cfg["field"])

        if scenario == "E13B1":
            status = "UNKNOWN"
        elif cfg["field"] not in applied or actual is None:
            status = "UNKNOWN"
        elif actual == cfg["value"]:
            status = "VERIFIED"
        else:
            status = "INVALID"

        record(
            "RUNTIME_PARAMETER_VALUE",
            status,
            applied_path,
            f"expected={cfg['value']}; observed={actual}"
        )

        # 5. Consumer activation
        lifecycle = applied.get("lifecycle", {})
        active = lifecycle.get(
            cfg["node"], {}
        ).get("label") == "active"

        if scenario == "E13B1":
            inactive_ok = (
                applied.get("velocity_smoother_launched") is False
                and actual is None
                and not nodes
                and cfg["node"] not in lifecycle
            )

            record(
                "OBSERVED_LAUNCH_CONSUMER_ABSENCE",
                "VERIFIED" if inactive_ok else "UNKNOWN",
                applied_path,
                "Observed launch only; "
                "does not establish global nonreachability"
            )
        else:
            record(
                "CONSUMER_ACTIVE",
                "VERIFIED" if active and len(nodes) == 1
                else "UNKNOWN",
                applied_path,
                f"active={active}; observed_nodes={len(nodes)}"
            )

        # 6. Node-to-package attribution
        if len(nodes) == 1:
            status = (
                "VERIFIED"
                if nodes[0].get("package") == cfg["package"]
                else "INVALID"
            )
        else:
            status = "UNKNOWN"

        record(
            "RECORDED_NODE_PACKAGE_ATTRIBUTION",
            status,
            graph_path,
            f"packages={[n.get('package') for n in nodes]}"
        )

        # 7. Node-to-topic publisher relation
        publisher_ok = (
            len(nodes) == 1
            and cfg["topic"] in nodes[0].get("publishers", [])
        )

        record(
            "NODE_PUBLISHES_TOPIC",
            "VERIFIED" if publisher_ok else "UNKNOWN",
            graph_path,
            f"publishers={[n.get('publishers') for n in nodes]}"
        )

output = ROOT / "evidence/week7_relation_audit.csv"

with output.open("w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

print("Saved:", output)
print("Total checks:", len(rows))
print("Status:", dict(Counter(
    r["audit_status"] for r in rows
)))

for relation in sorted({r["relation"] for r in rows}):
    subset = [
        r for r in rows if r["relation"] == relation
    ]
    print(relation, dict(Counter(
        r["audit_status"] for r in subset
    )))

print("\nNON-VERIFIED CHECKS:")

for r in rows:
    if r["audit_status"] != "VERIFIED":
        print(
            r["scenario"], r["run"],
            r["relation"], r["audit_status"],
            r["detail"]
        )
