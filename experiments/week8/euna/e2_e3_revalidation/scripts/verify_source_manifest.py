import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]
SOURCE = BASE / "source"

SEALED = (
    ROOT / "experiments/week5/_sealed/"
    "E1_original/nav2_params.yaml"
)

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
    return json.loads(path.read_text())

sealed_sha = sha256(SEALED)
results = []
errors = []

for scenario in ("E2", "E3"):
    for i in range(1, 4):
        run = f"run_{i:02d}"
        folder = SOURCE / scenario / run
        manifest = load(folder / "manifest.json")
        hashes = load(folder / "raw/hashes.json")

        local_errors = []
        file_checks = 0
        dir_checks = 0

        if manifest.get("missing") != []:
            local_errors.append("Manifest missing entries")

        for name, entry in manifest["entries"].items():
            if entry.get("exists") is not True:
                local_errors.append(f"{name}: exists flag")
                continue

            path = Path(entry["path"])

            if path.is_absolute():
                if name != "mutation/original":
                    local_errors.append(
                        f"{name}: unexpected absolute path"
                    )
                    continue
                path = SEALED
            else:
                path = folder / path

            if not path.exists():
                local_errors.append(f"{name}: missing")
                continue

            if "sha256" in entry:
                file_checks += 1
                if not path.is_file():
                    local_errors.append(f"{name}: not a file")
                elif sha256(path) != entry["sha256"]:
                    local_errors.append(f"{name}: hash mismatch")

            elif "files" in entry:
                dir_checks += 1
                if not path.is_dir():
                    local_errors.append(f"{name}: not a directory")
                else:
                    actual = sum(
                        p.is_file() for p in path.rglob("*")
                    )
                    if actual != entry["files"]:
                        local_errors.append(
                            f"{name}: file count {actual}"
                            f" != {entry['files']}"
                        )
            else:
                local_errors.append(f"{name}: no verification field")

        original = hashes["original"]["sha256"]
        modified = hashes["modified"]["sha256"]
        restored = hashes["restored"]["sha256"]

        observed = sha256(
            folder / "raw/observed_nav2_params.yaml"
        )

        mutation_checks = {
            "original_matches_sealed": original == sealed_sha,
            "modified_matches_observed": modified == observed,
            "modified_differs_original": modified != original,
            "recorded_restored_matches_original": restored == original,
            "restoration_flag": (
                hashes["restored"]["matches_original"] is True
            ),
        }

        for name, passed in mutation_checks.items():
            if not passed:
                local_errors.append(name)

        result = {
            "scenario": scenario,
            "run": run,
            "manifest_file_checks": file_checks,
            "manifest_directory_checks": dir_checks,
            "mutation_checks": mutation_checks,
            "errors": local_errors,
            "status": "PASS" if not local_errors else "FAIL",
        }

        results.append(result)
        errors.extend(
            f"{scenario}/{run}: {e}" for e in local_errors
        )

        print(
            f"{scenario}/{run}: {result['status']} | "
            f"files={file_checks} | "
            f"dirs={dir_checks} | "
            f"errors={len(local_errors)}"
        )

summary = {
    "source_commit": "a9bdd4250f138c877debbd0c49873374a0b6e4ac",
    "sealed_sha256": sealed_sha,
    "runs": len(results),
    "passed_runs": sum(r["status"] == "PASS" for r in results),
    "manifest_file_checks": sum(
        r["manifest_file_checks"] for r in results
    ),
    "manifest_directory_checks": sum(
        r["manifest_directory_checks"] for r in results
    ),
    "errors": errors,
    "results": results,
    "status": "PASS" if not errors else "FAIL",
}

out = BASE / "docs/source_manifest_verification.json"
out.write_text(json.dumps(summary, indent=2) + "\n")

print("\n===== SUMMARY =====")
for key in (
    "runs", "passed_runs",
    "manifest_file_checks",
    "manifest_directory_checks",
    "status"
):
    print(f"{key}: {summary[key]}")

for error in errors:
    print("ERROR:", error)

print("Saved:", out)
raise SystemExit(1 if errors else 0)
