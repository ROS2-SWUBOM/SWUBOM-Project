import csv
import hashlib
import json
from pathlib import Path

import yaml

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]
SOURCE = BASE / "source"

SEALED = (
    ROOT / "experiments/week5/_sealed/"
    "E1_original/nav2_params.yaml"
)

def load(path):
    return json.loads(path.read_text())

def load_yaml(path):
    return yaml.safe_load(path.read_text())

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def node_params(data, node):
    for key in (node, node.lstrip("/")):
        if key in data:
            return data[key]["ros__parameters"]
    raise KeyError(node)

def node_sections(path):
    sections = {}
    section = None

    for line in path.read_text().splitlines()[1:]:
        if line.startswith("  ") and not line.startswith("    "):
            section = line.strip().rstrip(":")
            sections[section] = []
        elif line.startswith("    ") and section:
            sections[section].append(
                line.strip().split(":", 1)[0]
            )

    return sections

def topic_endpoints(path):
    endpoints = []
    current = {}

    for line in path.read_text().splitlines():
        if line.startswith("Node name:"):
            current = {
                "name": line.split(":", 1)[1].strip()
            }
        elif line.startswith("Node namespace:"):
            current["namespace"] = line.split(":", 1)[1].strip()
        elif line.startswith("Endpoint type:"):
            current["type"] = line.split(":", 1)[1].strip()

            namespace = current.get("namespace", "/")
            name = namespace.rstrip("/") + "/" + current["name"]

            endpoints.append((name, current["type"]))

    return endpoints

sealed_yaml = load_yaml(SEALED)
sealed_sha = sha256(SEALED)

rows = []
details = []
errors = []

for scenario in ("E2", "E3"):
    for i in range(1, 4):
        run = f"run_{i:02d}"
        folder = SOURCE / scenario / run
        runtime = folder / "runtime"
        driving = runtime / "raw/driving"

        expected = 0.26 if scenario == "E2" else 0.078

        record = load(folder / "record.json")
        config = load(runtime / "applied_config.json")
        processes = load(runtime / "live_processes.json")
        window = load(runtime / "driving_snapshot_window.json")

        observed_file = folder / "raw/observed_nav2_params.yaml"
        observed_yaml = load_yaml(observed_file)

        dump = load_yaml(
            driving / "params/velocity_smoother.yaml"
        )

        dump_max = node_params(
            dump, "/velocity_smoother"
        )["max_velocity"]

        source_max = node_params(
            observed_yaml, "/velocity_smoother"
        )["max_velocity"]

        smoother = [
            p for p in processes
            if p.get("executable", "").endswith(
                "/nav2_velocity_smoother/velocity_smoother"
            )
        ]

        argv = smoother[0]["argv"] if len(smoother) == 1 else []

        param_paths = [
            argv[j + 1]
            for j in range(len(argv) - 1)
            if argv[j] == "--params-file"
        ]

        effective_matches = []

        for entry in config["parameter_files"]:
            if entry["runtime_path"] in param_paths:
                copied = runtime / entry["copy"]

                effective_matches.append(
                    copied.is_file()
                    and sha256(copied) == entry["sha256"]
                    and node_params(
                        load_yaml(copied),
                        "/velocity_smoother"
                    )["max_velocity"] == dump_max
                )

        launch_binding = any(
            "launch" in p.get("argv", [])
            and "nav2_bringup" in p.get("argv", [])
            and (
                "params_file:=" + record["target_file"]
            ) in p.get("argv", [])
            for p in processes
        )

        sections = node_sections(
            driving / "node_info/velocity_smoother.txt"
        )

        cmd_vel = topic_endpoints(
            driving / "cmd_vel_info.txt"
        )

        cmd_vel_nav = topic_endpoints(
            driving / "cmd_vel_nav_info.txt"
        )

        stage4_path = (
            folder / "integrity/scan_run/stage4_findings.json"
        )

        stage4 = load(stage4_path)
        findings = stage4["findings"]

        if scenario == "E2":
            mutation_ok = observed_yaml == sealed_yaml
        else:
            expected_yaml = load_yaml(SEALED)

            node_params(
                expected_yaml, "/velocity_smoother"
            )["max_velocity"][0] = 0.078

            mutation_ok = observed_yaml == expected_yaml

        checks = {
            "valid_run": record["validity"] == "VALID",
            "baseline_hash": (
                record["baseline_sha256"] == sealed_sha
            ),
            "observed_hash": (
                record["observed_sha256"] == sha256(observed_file)
            ),
            "mutation_semantics": mutation_ok,
            "source_parameter": source_max == [expected, 0.0, 1.0],
            "dump_parameter": dump_max == source_max,
            "applied_parameter": (
                config["observed_max_velocity"] == dump_max
            ),
            "applied_target_hash": (
                config["target_sha256"] == sha256(observed_file)
            ),
            "active_consumer": (
                config["lifecycle"]["/velocity_smoother"]["label"]
                == "active"
            ),
            "unique_consumer_process": len(smoother) == 1,
            "launch_binding": launch_binding,
            "effective_parameter_binding": (
                bool(effective_matches)
                and all(effective_matches)
            ),
            "node_subscribes_cmd_vel_nav": (
                "/cmd_vel_nav" in sections.get("Subscribers", [])
            ),
            "node_publishes_cmd_vel": (
                "/cmd_vel" in sections.get("Publishers", [])
            ),
            "topic_controller_publisher": (
                ("/controller_server", "PUBLISHER") in cmd_vel_nav
            ),
            "topic_smoother_subscriber": (
                ("/velocity_smoother", "SUBSCRIPTION") in cmd_vel_nav
            ),
            "topic_smoother_publisher": (
                ("/velocity_smoother", "PUBLISHER") in cmd_vel
            ),
            "topic_robot_subscriber": (
                ("/turtlebot3_diff_drive", "SUBSCRIPTION") in cmd_vel
            ),
            "nonzero_command_during_capture": (
                window["nonzero_cmd_vel_samples_during_capture"] > 0
            ),
            "recorded_p95_matches_expected": (
                abs(record["cmd_vel_p95"] - expected) < 1e-6
            ),
            "navigation_success": (
                record["navigation_result"] == "SUCCESS"
            ),
            "finding_count": (
                len(findings) == stage4["total_findings"] == 2
            ),
            "finding_types": {
                f["finding_id"] for f in findings
            } == {"hash_mismatch", "modified_known_package"},
            "unique_report_ids": (
                len({f["report_id"] for f in findings})
                == len(findings)
            ),
            "finding_artifact_match": all(
                f["package_name"] == "nav2_bringup"
                and record["target_file"] in f["affected_files"]
                for f in findings
            ),
        }

        failed = [key for key, value in checks.items() if not value]

        errors.extend(
            f"{scenario}/{run}: {key}" for key in failed
        )

        row = {
            "scenario": scenario,
            "run": run,
            "checks": len(checks),
            "passed": sum(checks.values()),
            "status": "PASS" if not failed else "FAIL",
            "source_max_velocity": source_max[0],
            "dump_max_velocity": dump_max[0],
            "cmd_vel_p95": record["cmd_vel_p95"],
            "nonzero_cmd_vel_samples": (
                window["nonzero_cmd_vel_samples_during_capture"]
            ),
            "finding_count": len(findings),
            "failed_checks": ";".join(failed),
        }

        rows.append(row)

        details.append({
            **row,
            "checks_detail": checks,
            "stage4_sha256": sha256(stage4_path),
            "consumer_executable": (
                smoother[0]["executable"] if len(smoother) == 1 else None
            ),
            "consumer_parameter_paths": param_paths,
            "cmd_vel_endpoints": cmd_vel,
            "cmd_vel_nav_endpoints": cmd_vel_nav,
        })

        print(
            f"{scenario}/{run}: {row['status']} | "
            f"{row['passed']}/{row['checks']} | "
            f"max_velocity={dump_max[0]}"
        )

out_csv = BASE / "docs/raw_evidence_audit.csv"

with out_csv.open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

summary = {
    "runs": len(rows),
    "passed_runs": sum(r["status"] == "PASS" for r in rows),
    "total_checks": sum(r["checks"] for r in rows),
    "passed_checks": sum(r["passed"] for r in rows),
    "findings": sum(r["finding_count"] for r in rows),
    "crg_predictions_used": False,
    "errors": errors,
    "status": "PASS" if not errors else "FAIL",
    "details": details,
}

out_json = BASE / "docs/raw_evidence_audit.json"
out_json.write_text(json.dumps(summary, indent=2) + "\n")

print("\n===== SUMMARY =====")

for key, value in summary.items():
    if key != "details":
        print(f"{key}: {value}")

print("Saved:", out_csv)
print("Saved:", out_json)

raise SystemExit(1 if errors else 0)
