from pathlib import Path
from collections import Counter
from copy import deepcopy
import hashlib
import json
import csv
import math
import yaml

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[2]
SOURCE = PROJECT / "experiments/week5"

ORIGINAL = SOURCE / "_sealed/E1_original/nav2_params.yaml"

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def load(p):
    return json.loads(p.read_text())

def load_yaml(p):
    return yaml.safe_load(p.read_text())

original_config = load_yaml(ORIGINAL)
rows = []

for scenario in ["E2", "E3"]:
    for run in ["run_01", "run_02", "run_03"]:

        base = SOURCE / scenario / run

        raw = base / "raw/observed_nav2_params.yaml"
        stage4 = base / "integrity/scan_run/stage4_findings.json"
        applied_path = base / "runtime/applied_config.json"
        summary_path = base / "runtime/navigation_summary.json"
        graph_path = base / "runtime/runtime_graph.json"
        patch_path = base / "gt/original_vs_observed.patch"

        applied = load(applied_path)
        summary = load(summary_path)
        observed_config = load_yaml(raw)

        expected_velocity = (
            [0.26, 0.0, 1.0]
            if scenario == "E2"
            else [0.078, 0.0, 1.0]
        )

        def record(relation, status, sources, detail):
            rows.append({
                "dataset": "week5",
                "scenario": scenario,
                "run": run,
                "relation": relation,
                "audit_status": status,
                "source": ";".join(
                    str(p.relative_to(PROJECT))
                    for p in sources
                ),
                "source_sha256": ";".join(
                    sha(p) if p.is_file() else "MISSING"
                    for p in sources
                ),
                "detail": detail,
                "scope": "ARTIFACT_AND_OBSERVED_RUNTIME",
            })

        # 1. Finding and artifact hash consistency
        findings = load(stage4)["findings"]

        details = [
            e.get("detail", "")
            for f in findings
            for e in f.get("evidence", [])
            if e.get("kind") == "hash_mismatch"
        ]

        hash_ok = (
            len(details) == 2
            and sha(ORIGINAL) != sha(raw)
            and applied.get("target_sha256") == sha(raw)
            and all(
                f"baseline_sha256={sha(ORIGINAL)}" in d
                and f"observed_sha256={sha(raw)}" in d
                for d in details
            )
        )

        record(
            "FINDING_ARTIFACT_HASH",
            "VERIFIED" if hash_ok else "INVALID",
            [ORIGINAL, raw, stage4, applied_path],
            f"observed_sha256={sha(raw)}"
        )

        # 2. YAML semantic change
        expected_config = deepcopy(original_config)

        if scenario == "E3":
            expected_config[
                "velocity_smoother"
            ]["ros__parameters"][
                "max_velocity"
            ][0] = 0.078

        semantic_ok = observed_config == expected_config

        record(
            "YAML_SEMANTIC_CHANGE",
            "VERIFIED" if semantic_ok else "INVALID",
            [ORIGINAL, raw],
            "No semantic change" if scenario == "E2"
            else "Only max_velocity[0] changed to 0.078"
        )

        # 3. Recorded patch consistency
        patch = patch_path.read_text()

        removed = [
            x[1:].strip()
            for x in patch.splitlines()
            if x.startswith("-")
            and not x.startswith("---")
        ]

        added = [
            x[1:].strip()
            for x in patch.splitlines()
            if x.startswith("+")
            and not x.startswith("+++")
        ]

        if scenario == "E2":
            patch_ok = (
                not removed
                and any(x.startswith("#") for x in added)
                and all(
                    not x or x.startswith("#")
                    for x in added
                )
            )
        else:
            patch_ok = (
                removed == [
                    "max_velocity: [0.26, 0.0, 1.0]"
                ]
                and added == [
                    "max_velocity: [0.078, 0.0, 1.0]"
                ]
            )

        record(
            "RECORDED_PATCH_CONSISTENCY",
            "VERIFIED" if patch_ok and semantic_ok
            else "INVALID",
            [patch_path, ORIGINAL, raw],
            f"removed={removed}; added={added}"
        )

        # 4. Effective parameter file integrity
        checks = []
        sources = [applied_path]

        for item in applied.get("parameter_files", []):
            p = base / "runtime" / item["copy"]
            sources.append(p)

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
            sources,
            f"file_checks={checks}"
        )

        # 5. Runtime parameter value
        actual = applied.get("observed_max_velocity")

        value_ok = (
            actual == expected_velocity
            and applied.get("expected_max_velocity")
            == expected_velocity
        )

        record(
            "RUNTIME_PARAMETER_VALUE",
            "VERIFIED" if value_ok
            else "UNKNOWN" if actual is None
            else "INVALID",
            [applied_path],
            f"expected={expected_velocity}; observed={actual}"
        )

        # 6. Consumer lifecycle state
        lifecycle = applied.get("lifecycle", {})
        state = lifecycle.get("/velocity_smoother", {})

        active = (
            state.get("label") == "active"
            and state.get("id") == 3
        )

        record(
            "CONSUMER_LIFECYCLE_ACTIVE",
            "VERIFIED" if active else "UNKNOWN",
            [applied_path],
            f"lifecycle={state}"
        )

        # 7. Recorded navigation summary
        p95 = summary.get(
            "cmd_vel_positive_linear_p95"
        )

        p95_ok = (
            p95 is not None
            and math.isclose(
                p95,
                expected_velocity[0],
                abs_tol=0.000001
            )
            and summary.get("cmd_vel_samples", 0) > 0
            and summary.get("capture_seconds") == 90.0
        )

        record(
            "CMD_VEL_P95_SUMMARY",
            "VERIFIED" if p95_ok
            else "UNKNOWN" if p95 is None
            else "INVALID",
            [summary_path],
            f"p95={p95}; "
            f"odom={summary.get('odom_path_length_m')}"
        )

        # 8. Direct runtime publisher evidence
        if graph_path.is_file():
            graph = load(graph_path)

            nodes = [
                n for n in graph.get("nodes", [])
                if n.get("node") == "/velocity_smoother"
            ]

            publisher_ok = (
                bool(nodes)
                and all(
                    "/cmd_vel" in n.get("publishers", [])
                    for n in nodes
                )
            )

            status = (
                "VERIFIED" if publisher_ok else "UNKNOWN"
            )

            detail = "Same-run runtime graph checked"

        else:
            status = "UNKNOWN"
            detail = "Same-run runtime graph unavailable"

        record(
            "NODE_PUBLISHES_TOPIC",
            status,
            [graph_path],
            detail
        )

output = ROOT / "evidence/week5_e2_e3_relation_audit.csv"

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
    print(relation, dict(Counter(
        r["audit_status"] for r in rows
        if r["relation"] == relation
    )))

print("\nNON-VERIFIED CHECKS:")

for r in rows:
    if r["audit_status"] != "VERIFIED":
        print(
            r["scenario"],
            r["run"],
            r["relation"],
            r["audit_status"],
            r["detail"]
        )
