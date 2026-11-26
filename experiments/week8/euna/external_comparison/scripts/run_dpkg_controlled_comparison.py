import csv
import difflib
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))

from tools_week5.scan_integrity import scan

OUT = ROOT / (
    "experiments/week8/euna/external_comparison/"
    "results/dpkg_integrity"
)

meta = json.loads(
    (OUT / "sandbox_metadata.json").read_text()
)

preflight = json.loads(
    (OUT / "sandbox_preflight.json").read_text()
)

assert preflight["exit_code"] == 0
assert not preflight["stdout"]
assert not preflight["stderr"]

sandbox = Path(meta["sandbox"]).resolve()
root = Path(meta["root"]).resolve()
admin = Path(meta["admindir"]).resolve()
target = Path(meta["target"]).resolve()
baseline = Path(meta["baseline"]).resolve()
source = Path(meta["original_source"]).resolve()

assert sandbox.is_relative_to(Path("/dev/shm"))
assert root.is_relative_to(sandbox)
assert admin.is_relative_to(root)
assert target.is_relative_to(root)
assert baseline.is_relative_to(sandbox)
assert target != baseline
assert target != source

original = baseline.read_bytes()

expected_sha = meta["baseline_sha256"]
expected_md5 = meta["baseline_md5"]

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def md5(data):
    return hashlib.md5(data).hexdigest()

assert sha256(original) == expected_sha
assert md5(original) == expected_md5
assert source.read_bytes() == original
assert target.read_bytes() == original

old = b"save_map_timeout = 2.0"
new = b"save_map_timeout = 4.0"

assert original.count(old) == 1

conditions = [
    ("D1", "NORMAL", original, False),
    (
        "D2",
        "COMMENT_ONLY",
        original + b"\n# Controlled integrity experiment\n",
        True,
    ),
    (
        "D3",
        "CONFIGURATION_CHANGED",
        original.replace(old, new, 1),
        True,
    ),
    ("D4", "RESTORED", original, False),
]

version = subprocess.check_output(
    ["dpkg-query", "-W", "-f=${Version}", meta["package"]],
    text=True
).strip()

command = [
    "dpkg",
    "--root=" + str(root),
    "--admindir=" + str(admin),
    "-V",
    meta["package"],
]

result_root = OUT / "controlled_comparison"
result_root.mkdir(exist_ok=False)

rows = []

try:
    for condition, description, data, expected_changed in conditions:

        print(f"\n=== {condition}: {description} ===")

        case = result_root / condition
        case.mkdir()

        target.write_bytes(data)

        observed = target.read_bytes()

        observed_sha = sha256(observed)
        observed_md5 = md5(observed)

        assert observed == data
        assert (observed_sha != expected_sha) == expected_changed
        assert (observed_md5 != expected_md5) == expected_changed

        (case / "target_snapshot.launch.py").write_bytes(observed)

        diff = "".join(difflib.unified_diff(
            original.decode().splitlines(keepends=True),
            observed.decode().splitlines(keepends=True),
            fromfile="baseline",
            tofile=condition,
        ))

        (case / "mutation.diff").write_text(diff)

        dpkg_result = subprocess.run(
            command,
            capture_output=True,
            text=True,
        )

        (case / "dpkg_stdout.txt").write_text(
            dpkg_result.stdout
        )

        (case / "dpkg_stderr.txt").write_text(
            dpkg_result.stderr
        )

        lines = [
            line for line in dpkg_result.stdout.splitlines()
            if line.strip()
        ]

        target_relative = "/" + str(target.relative_to(root))

        target_reports = [
            line for line in lines
            if line.split()[-1] == target_relative
            and len(line.split()[0]) >= 3
            and line.split()[0][2] == "5"
        ]

        dpkg_detected = bool(target_reports)

        dpkg_valid = (
            dpkg_result.returncode == 0
            and not dpkg_result.stderr.strip()
            and len(lines) == len(target_reports)
        )

        dpkg_record = {
            "command": command,
            "exit_code": dpkg_result.returncode,
            "stdout": dpkg_result.stdout,
            "stderr": dpkg_result.stderr,
            "target_mismatch_detected": dpkg_detected,
            "valid_execution": dpkg_valid,
        }

        (case / "dpkg_result.json").write_text(
            json.dumps(dpkg_record, indent=2) + "\n"
        )

        swubom = scan(
            target=target,
            baseline=baseline,
            baseline_sha256=expected_sha,
            package="nav2_map_server",
            version="1.1.20",
            out=case / "swubom",
        )

        swubom_detected = (
            swubom["integrity_status"] == "MISMATCH"
            and "hash_mismatch" in swubom["finding_ids"]
        )

        swubom_valid = (
            swubom["integrity_status"]
            == ("MISMATCH" if expected_changed else "MATCH")
            and (
                "hash_mismatch" in swubom["finding_ids"]
            ) == expected_changed
        )

        passed = (
            dpkg_valid
            and swubom_valid
            and dpkg_detected == expected_changed
            and swubom_detected == expected_changed
        )

        row = {
            "condition": condition,
            "description": description,
            "apt_version": version,
            "expected_changed": expected_changed,
            "observed_md5": observed_md5,
            "observed_sha256": observed_sha,
            "dpkg_exit_code": dpkg_result.returncode,
            "dpkg_detected": dpkg_detected,
            "dpkg_valid": dpkg_valid,
            "swubom_status": swubom["integrity_status"],
            "swubom_detected": swubom_detected,
            "swubom_finding_ids": ";".join(
                swubom["finding_ids"]
            ),
            "result": "PASS" if passed else "FAIL",
        }

        rows.append(row)

        (case / "comparison.json").write_text(
            json.dumps(row, indent=2) + "\n"
        )

        print(json.dumps(row, indent=2))

finally:
    target.write_bytes(original)

    assert target.read_bytes() == original
    assert source.read_bytes() == original
    assert baseline.read_bytes() == original

    print("\nSandbox restored.")
    print("Host target unchanged.")

with (result_root / "comparison_summary.csv").open(
    "w", newline=""
) as f:
    writer = csv.DictWriter(
        f, fieldnames=list(rows[0])
    )
    writer.writeheader()
    writer.writerows(rows)

metrics = {
    "experiment": "controlled_same_file_comparison",
    "condition_count": len(rows),
    "passed_conditions": sum(
        r["result"] == "PASS" for r in rows
    ),
    "dpkg_correct_conditions": sum(
        r["dpkg_valid"]
        and r["dpkg_detected"] == r["expected_changed"]
        for r in rows
    ),
    "swubom_correct_conditions": sum(
        r["swubom_detected"] == r["expected_changed"]
        and r["swubom_status"] == (
            "MISMATCH" if r["expected_changed"] else "MATCH"
        )
        for r in rows
    ),
    "host_target_unchanged": source.read_bytes() == original,
    "sandbox_target_restored": target.read_bytes() == original,
    "runtime_execution_performed": False,
    "limitations": [
        "Single target file",
        "One execution per condition",
        "Controlled synthetic mutations",
        "dpkg checks 35 reference files",
        "SWUBOM scans one explicit target file",
        "SHA256 baseline derived from installed file",
        "No runtime behavior or control reachability validation",
        "No general detection accuracy claim",
    ],
}

(result_root / "comparison_metrics.json").write_text(
    json.dumps(metrics, indent=2) + "\n"
)

print("\n=== FINAL METRICS ===")
print(json.dumps(metrics, indent=2))

if len(rows) != 4 or metrics["passed_conditions"] != 4:
    raise SystemExit("Comparison requires review")
