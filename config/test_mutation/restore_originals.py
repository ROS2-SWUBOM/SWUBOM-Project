"""
restore_originals.py

.mutation_bak 파일을 찾아 원본으로 복원하고 backup을 삭제한다.

사용법:
    python config/test_mutation/restore_originals.py [search_root]
    search_root 기본값: ~/ros2_ws
"""

import sys
from pathlib import Path

BACKUP_SUFFIX = ".mutation_bak"


def restore(search_root: Path) -> None:
    backups = list(search_root.rglob(f"*{BACKUP_SUFFIX}"))

    if not backups:
        print(f"[INFO] No backup files found under: {search_root}")
        return

    for backup in backups:
        original = Path(str(backup).removesuffix(BACKUP_SUFFIX))
        backup.replace(original)
        print(f"[OK] Restored: {original}")

    print(f"\nRestored {len(backups)} file(s).")


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) >= 2 else Path.home() / "ros2_ws"
    if not root.exists():
        print(f"[ERROR] search root not found: {root}")
        sys.exit(1)
    restore(root)
