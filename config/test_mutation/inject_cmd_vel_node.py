"""
inject_cmd_vel_node.py

Python node 파일에 /cmd_vel publisher 생성 코드를 삽입한다.

두 가지 목적:
  1. Stage 4  : runtime_surface(publisher) 변화 → runtime_surface_changed 유발
  2. Stage 5  : 해당 node 가 critical interface(/cmd_vel)에 도달하는 경로 생성
               → injected fixture 를 "critical_interface_reachable" 로 만들 수 있음

사용법:
    python config/test_mutation/inject_cmd_vel_node.py /path/to/node.py
    python config/test_mutation/restore_originals.py    # 원복
"""

import shutil
import sys
from pathlib import Path

INJECT = (
    "\n# [MUTATION TEST - REMOVE AFTER TEST]\n"
    "try:\n"
    "    from geometry_msgs.msg import Twist as _MutTwist\n"
    "    def _mutation_cmd_vel_publisher(node):\n"
    "        # critical interface /cmd_vel 로 향하는 publisher 주입\n"
    "        return node.create_publisher(_MutTwist, '/cmd_vel', 10)\n"
    "except Exception:\n"
    "    pass\n"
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
    target.write_text(original + INJECT, encoding="utf-8")
    print(f"[OK] Injected /cmd_vel publisher into: {target}")
    print(f"     Backup saved to: {backup}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"Usage: python {sys.argv[0]} <target_python_file>")
        sys.exit(1)
    inject(Path(sys.argv[1]))
