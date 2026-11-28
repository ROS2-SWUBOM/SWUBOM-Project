import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

PKG = "ros-humble-nav2-map-server"

OUT = Path(
    "experiments/week8/euna/external_comparison/"
    "results/dpkg_integrity"
)

REL = Path(
    "opt/ros/humble/share/nav2_map_server/"
    "launch/map_saver_server.launch.py"
)

SOURCE = Path("/") / REL

EXPECTED_SHA256 = (
    "c6d4d6ba4d7930b6eeb2dc9a27a688f333"
    "49df7f2082d982c56bd0d924f588b8"
)

EXPECTED_MD5 = "7364cd45de46b17c7062894648850cba"

original = SOURCE.read_bytes()

assert hashlib.sha256(original).hexdigest() == EXPECTED_SHA256
assert hashlib.md5(original).hexdigest() == EXPECTED_MD5

sandbox = Path(tempfile.mkdtemp(
    prefix="swubom_dpkg_",
    dir="/dev/shm"
))

root = sandbox / "root"
admin = root / "var/lib/dpkg"
info = admin / "info"

info.mkdir(parents=True)
(admin / "updates").mkdir()
(admin / "triggers").mkdir()

status = subprocess.check_output(
    ["dpkg-query", "-s", PKG],
    text=True
)

(admin / "status").write_text(status.rstrip() + "\n\n")
(admin / "available").touch()

for suffix in ["list", "md5sums"]:
    shutil.copy2(
        Path("/var/lib/dpkg/info") / f"{PKG}.{suffix}",
        info / f"{PKG}.{suffix}"
    )

reference = info / f"{PKG}.md5sums"

copied = 0

for line in reference.read_text().splitlines():
    expected, relative = line.split(maxsplit=1)
    relative = Path(relative.strip())

    assert not relative.is_absolute()
    assert ".." not in relative.parts

    src = Path("/") / relative
    dst = root / relative

    assert src.is_file()

    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)

    actual = hashlib.md5(dst.read_bytes()).hexdigest()
    assert actual == expected, str(relative)

    copied += 1

target = root / REL

baseline = sandbox / "baseline.launch.py"
baseline.write_bytes(original)
baseline.chmod(0o444)

metadata = {
    "package": PKG,
    "sandbox": str(sandbox),
    "root": str(root),
    "admindir": str(admin),
    "target": str(target),
    "baseline": str(baseline),
    "original_source": str(SOURCE),
    "baseline_sha256": EXPECTED_SHA256,
    "baseline_md5": EXPECTED_MD5,
    "copied_reference_files": copied,
}

(OUT / "sandbox_metadata.json").write_text(
    json.dumps(metadata, indent=2) + "\n"
)

print(json.dumps(metadata, indent=2))
