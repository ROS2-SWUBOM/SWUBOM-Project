from pathlib import Path
from collections import Counter
import hashlib
import json
import csv
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[2]

SOURCE = PROJECT / "experiments/week5"

HANDOFF = (
    PROJECT / "experiments/week6/week5_crg_v2_week5"
)

REGION = "imu.angular_velocity.z.noise.mean"

rows = []

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def load(p):
    return json.loads(p.read_text())

def xml_values(p):
    root = ET.parse(p).getroot()
    values = {}

    def walk(node, path):
        values[path] = (
            (node.text or "").strip(),
            tuple(sorted(node.attrib.items()))
        )

        counts = Counter()

        for child in node:
            counts[child.tag] += 1
            walk(
                child,
                f"{path}/{child.tag}[{counts[child.tag]}]"
            )

    walk(root, root.tag)
    return values

original = SOURCE / "_sealed/E5_original/waffle.model"

for run in ["run_02", "run_04", "run_05"]:
    base = SOURCE / "E5" / run

    inputs = (
        HANDOFF / "02_full_results/E5" / run / "inputs"
    )

    raw = base / "raw/observed_waffle.model"
    stage4 = base / "integrity/scan_run/stage4_findings.json"
    enriched = inputs / "stage4_findings_region_enriched.json"
    scoped = inputs / "runtime_graph_scoped_complete.json"

    def record(relation, status, sources, detail):
        rows.append({
            "dataset": "week5",
            "scenario": "E5",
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
            "scope": "MODIFIED_IMU_REGION_OBSERVED_LAUNCH",
        })

    # 1. Original and observed artifact hashes
    findings = load(stage4)["findings"]

    details = [
        e.get("detail", "")
        for f in findings
        for e in f.get("evidence", [])
        if e.get("kind") == "hash_mismatch"
    ]

    hash_ok = (
        len(details) == 2
        and sha(original) != sha(raw)
        and all(
            f"baseline_sha256={sha(original)}" in d
            and f"observed_sha256={sha(raw)}" in d
            for d in details
        )
    )

    record(
        "FINDING_ARTIFACT_HASH",
        "VERIFIED" if hash_ok else "INVALID",
        [original, raw, stage4],
        f"baseline={sha(original)}; observed={sha(raw)}"
    )

    # 2. Independent XML region comparison
    before = xml_values(original)
    after = xml_values(raw)

    changes = [
        (k, before.get(k), after.get(k))
        for k in sorted(set(before) | set(after))
        if before.get(k) != after.get(k)
    ]

    region_ok = (
        len(changes) == 1
        and re.search(
            r"/imu\[\d+\]/angular_velocity\[\d+\]"
            r"/z\[\d+\]/noise\[\d+\]/mean\[\d+\]$",
            changes[0][0]
        ) is not None
        and changes[0][1][0] == "0.0"
        and changes[0][2][0] == "0.2"
    )

    record(
        "ARTIFACT_REGION_CHANGE",
        "VERIFIED" if region_ok else "INVALID",
        [original, raw],
        repr(changes)
    )

    # 3. Enriched finding consistency
    raw_map = {
        f["report_id"]: f for f in findings
    }

    enriched_map = {
        f["report_id"]: f
        for f in load(enriched)["findings"]
    }

    annotation_ok = (
        set(raw_map) == set(enriched_map)
    )

    for key, f in enriched_map.items():
        expected = [{
            "file": f["affected_files"][0],
            "region_id": REGION,
        }]

        annotation_ok = (
            annotation_ok
            and f.get("affected_regions") == expected
            and {
                k: v for k, v in f.items()
                if k != "affected_regions"
            } == raw_map.get(key)
        )

    record(
        "REGION_ANNOTATION_CONSISTENCY",
        "VERIFIED" if annotation_ok and region_ok
        else "INVALID",
        [original, raw, stage4, enriched],
        f"region={REGION}; annotation_ok={annotation_ok}"
    )

    # 4. Recorded IMU measurement
    summary = base / "runtime/imu_idle_summary.json"
    d = load(summary)

    measurement_ok = (
        d.get("sample_count", 0) > 0
        and d.get("expected_noise_mean") == 0.2
        and abs(
            d.get("angular_velocity_z_mean", 999) - 0.2
        ) <= 0.001
    )

    record(
        "IMU_EFFECT_SUMMARY",
        "VERIFIED" if measurement_ok else "INVALID",
        [summary],
        json.dumps(d)
    )

    # 5. Recorded subscriber count
    count = d.get("subscriber_count_before_probe")

    record(
        "IMU_SUBSCRIBER_COUNT_SUMMARY",
        "VERIFIED" if count == 0
        else "UNKNOWN" if count is None
        else "INVALID",
        [summary],
        f"subscriber_count_before_probe={count}"
    )

    # 6-8. Original ROS CLI evidence
    checks = [
        (
            "IMU_NODE_PUBLISHES_IMU",
            base / "runtime/turtlebot3_imu_node_info.txt",
            "Publishers:",
            "/imu:"
        ),
        (
            "DIFF_DRIVE_SUBSCRIBES_CMD_VEL",
            base / "runtime/turtlebot3_diff_drive_node_info.txt",
            "Subscribers:",
            "/cmd_vel:"
        ),
        (
            "IMU_TOPIC_ZERO_SUBSCRIBERS",
            base / "runtime/imu_topic_info.txt",
            None,
            "Subscription count: 0"
        ),
    ]

    for relation, p, section, target in checks:
        if not p.is_file():
            status = "UNKNOWN"
            detail = "Original CLI evidence missing"
        else:
            text = p.read_text()

            if section:
                part = text.split(section, 1)
                lines = []

                if len(part) == 2:
                    for line in part[1].splitlines():
                        if line.strip() and not line.startswith("    "):
                            break
                        lines.append(line)

                text = "\n".join(lines)

            status = (
                "VERIFIED" if target in text
                else "UNKNOWN"
            )

            detail = f"expected={target}"

        record(relation, status, [p], detail)

    # 9. Derived runtime graph consistency
    graph = load(scoped)
    nodes = {
        n["node"]: n for n in graph["nodes"]
    }

    graph_ok = (
        "/imu" in nodes.get(
            "/turtlebot3_imu", {}
        ).get("publishers", [])
        and "/cmd_vel" in nodes.get(
            "/turtlebot3_diff_drive", {}
        ).get("subscribers", [])
        and graph["capture"]["scope"]["assertions"].get(
            "imu_subscriber_count"
        ) == 0
    )

    record(
        "DERIVED_SCOPED_GRAPH_CONSISTENCY",
        "VERIFIED" if graph_ok else "INVALID",
        [scoped],
        "Internal consistency only; not source authenticity"
    )

    # 10. Scoped graph provenance
    manifest = inputs / "manifest.json"

    if manifest.is_file():
        m = load(manifest)
        source_graph = base / "runtime/imu_graph.json"

        hashes_ok = (
            sha(stage4) == m["source_stage4_sha256"]
            and sha(enriched) == m["stage4_output_sha256"]
            and sha(scoped) == m["runtime_output_sha256"]
        )

        if not hashes_ok:
            status = "INVALID"
        elif not source_graph.is_file():
            status = "UNKNOWN"
        else:
            status = (
                "VERIFIED"
                if sha(source_graph) == m["source_imu_graph_sha256"]
                else "INVALID"
            )

        record(
            "SCOPED_GRAPH_PROVENANCE",
            status,
            [manifest, stage4, enriched, scoped, source_graph],
            f"manifest_output_hashes_ok={hashes_ok}; "
            f"source_graph_exists={source_graph.is_file()}"
        )
    else:
        record(
            "SCOPED_GRAPH_PROVENANCE",
            "UNKNOWN",
            [manifest, scoped],
            "No manifest; raw node relations audited separately"
        )

output = ROOT / "evidence/week5_e5_relation_audit.csv"

with output.open("w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

print("Saved:", output)
print("Total checks:", len(rows))
print("Status:", dict(Counter(
    r["audit_status"] for r in rows
)))

for run in ["run_02", "run_04", "run_05"]:
    print(run, dict(Counter(
        r["audit_status"] for r in rows
        if r["run"] == run
    )))

print("\nNON-VERIFIED CHECKS:")

for r in rows:
    if r["audit_status"] != "VERIFIED":
        print(
            r["run"],
            r["relation"],
            r["audit_status"],
            r["detail"]
        )
