"""
inject_network_keyword.py

Python 파일에 network keyword (socket, base64) import를 삽입한다.
suspicious_network_behavior finding (threshold=2) 유발용.

사용법:
    python config/test_mutation/inject_network_keyword.py /path/to/node.py
"""

import shutil
import sys
from pathlib import Path

INJECT = (
    "\n# [MUTATION TEST - REMOVE AFTER TEST]\n"
    "import socket\n"
    "import base64\n"
    "# [/MUTATION TEST]\n"
)
BACKUP_SUFFIX = ".mutation_bak"


def inject(target: Path) -> None:
    if not target.exists():
        print(f"[ERROR] file not found: {target}")
        sys.exit(1)

    backup = target.with_suffix(target.suffix + BACKUP_SUFFIX)
    if backup.exists():
        print(f"[SKIP] backup already exists: {backup} — restore first")
        sys.exit(1)

    shutil.copy2(target, backup)
    original = target.read_text(encoding="utf-8", errors="replace")
    target.write_text(INJECT + original, encoding="utf-8")
    print(f"[OK] Injected network keywords into: {target}")
    print(f"     Backup saved to: {backup}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"Usage: python {sys.argv[0]} <target_python_file>")
        sys.exit(1)
    inject(Path(sys.argv[1]))
