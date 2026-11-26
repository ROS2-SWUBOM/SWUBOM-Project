import json
import hashlib
import copy
from pathlib import Path

ROOT = Path("experiments/week8/euna")

OLD_B3 = "6a1d240264845f2517682f2e554c7fac1c5a5049"
NEW_B3 = "4974eae02fcc3262eac1390f836a533f440aefa1"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def descriptor(path):
    path = Path(path)
    assert path.is_file(), path
    return {
        "path": str(path),
        "sha256": sha(path),
    }

def verify_descriptors(value):
    if isinstance(value, dict):
        if "path" in value and "sha256" in value:
            path = Path(value["path"])
            assert path.is_file(), path
            assert sha(path) == value["sha256"], path
        else:
            for item in value.values():
                verify_descriptors(item)
    elif isinstance(value, list):
        for item in value:
            verify_descriptors(item)

all_runs = []
added = []
source_hashes = []
scoped_hashes = []
pending = []

for dataset in ("week5", "week7"):
    old_path = (
        ROOT / "inputs" /
        f"{dataset}_input_manifest_after_fix.json"
    )

    new_path = (
        ROOT / "inputs" /
        f"{dataset}_input_manifest_final.json"
    )

    assert not new_path.exists(), new_path

    old = json.loads(old_path.read_text())
    verify_descriptors(old)

    data = copy.deepcopy(old)

    assert data["models"]["B3"] == OLD_B3
    data["models"]["B3"] = NEW_B3

    for row in data["runs"]:
        if not (
            dataset == "week5"
            and row["scenario"] == "E5"
            and row["run"] in {"run_04", "run_05"}
        ):
            continue

        run = row["run"]

        raw = Path(
            f"experiments/week5/E5/{run}/runtime/imu_graph.json"
        )

        scoped = Path(row["runtime_graph"]["path"])
        manifest_path = scoped.with_name("manifest.json")

        manifest = json.loads(manifest_path.read_text())

        assert manifest["schema_version"] == (
            "crg-v2.1-week5-inputs-1.0"
        )

        assert Path(
            manifest["source_imu_graph"]
        ).parts[-len(raw.parts):] == raw.parts

        assert Path(
            manifest["runtime_output"]
        ).parts[-4:] == (
            "E5", run, "inputs", scoped.name
        )

        assert sha(raw) == manifest["source_imu_graph_sha256"]
        assert sha(scoped) == manifest["runtime_output_sha256"]
        assert sha(scoped) == row["runtime_graph"]["sha256"]

        assert row["raw_stage4"]["sha256"] == (
            manifest["source_stage4_sha256"]
        )

        assert row["stage4"]["sha256"] == (
            manifest["stage4_output_sha256"]
        )

        row["recorded_imu_source"] = descriptor(raw)
        row["recorded_imu_manifest"] = descriptor(manifest_path)

        source_hashes.append(sha(raw))
        scoped_hashes.append(sha(scoped))

        added.extend([
            str(raw),
            str(manifest_path),
        ])

        print(f"E5 {run}: PROVENANCE PASS")

    restored = copy.deepcopy(data)
    restored["models"]["B3"] = OLD_B3

    for row in restored["runs"]:
        row.pop("recorded_imu_source", None)
        row.pop("recorded_imu_manifest", None)

    assert restored == old, "Unexpected input modification"

    verify_descriptors(data)

    pending.append((new_path, data))
    all_runs.extend(data["runs"])

assert len(all_runs) == 33
assert sum(r["finding_count"] for r in all_runs) == 42

assert len({
    (r["dataset"], r["scenario"], r["run"])
    for r in all_runs
}) == 33

assert len(added) == 4
assert len(set(source_hashes)) == 1
assert len(set(scoped_hashes)) == 1

for path, data in pending:
    with path.open("x") as f:
        f.write(json.dumps(data, indent=2) + "\n")
    print("Saved:", path)

print("\n=== FINAL INPUT MANIFEST ===")
print("Runs:", len(all_runs))
print("Findings:", sum(r["finding_count"] for r in all_runs))
print("Additional provenance files:", len(added))
print("Unique original IMU content hashes:", len(set(source_hashes)))
print("Unique scoped graph hashes:", len(set(scoped_hashes)))
print("Original analysis inputs preserved: YES")
print("FINAL INPUT MANIFEST: PASS")
