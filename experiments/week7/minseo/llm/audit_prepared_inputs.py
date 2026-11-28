import json
import hashlib
from pathlib import Path

BASE = Path(__file__).resolve().parent
INPUT_DIR = BASE / "prepared"
REPORT = BASE / "input_audit_report.txt"

files = sorted(INPUT_DIR.glob("E*_prepared.json"))

def count_items(obj):
    if isinstance(obj, dict):
        return sum(count_items(v) for v in obj.values())
    if isinstance(obj, list):
        return len(obj) + sum(count_items(v) for v in obj)
    return 0

def get_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

lines = []
lines.append("WEEK7 LLM INPUT AUDIT")
lines.append("=" * 60)
lines.append(f"Total prepared inputs: {len(files)}")
lines.append("")

hash_groups = {}

for file in files:
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
        digest = get_hash(file)
        hash_groups.setdefault(digest, []).append(file.name)

        lines.append(f"[OK] {file.name}")
        lines.append(f"  Size: {file.stat().st_size} bytes")
        lines.append(f"  Top-level type: {type(data).__name__}")

        if isinstance(data, dict):
            lines.append(f"  Keys: {list(data.keys())}")

        lines.append(f"  Nested list/dict item count: {count_items(data)}")
        lines.append(f"  SHA256: {digest}")
        lines.append("")

    except Exception as e:
        lines.append(f"[ERROR] {file.name}: {e}")
        lines.append("")

lines.append("DUPLICATE FILE HASHES")
lines.append("-" * 60)

duplicate_found = False

for digest, names in hash_groups.items():
    if len(names) > 1:
        duplicate_found = True
        lines.append(f"Hash: {digest}")
        for name in names:
            lines.append(f"  {name}")

if not duplicate_found:
    lines.append("No byte-identical files detected.")

lines.append("")
lines.append("EXPECTED 15 INPUTS")
lines.append("-" * 60)

if len(files) == 15:
    lines.append("PASS: 15 inputs found.")
else:
    lines.append(f"WARNING: Expected 15 inputs, found {len(files)}.")

text = "\n".join(lines)
REPORT.write_text(text, encoding="utf-8")

print(text)
print(f"\nReport saved: {REPORT}")
