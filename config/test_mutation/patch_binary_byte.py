"""
patch_binary_byte.py

실행 파일의 1바이트를 패치해 hash_mismatch finding 유발.
(hash_mismatch는 A파트 integrity_findings.py 담당이므로 Stage A 연동 테스트용)

사용법:
    python config/test_mutation/patch_binary_byte.py /path/to/binary [byte_offset]
    byte_offset 기본값: 100
"""

import shutil
import sys
from pathlib import Path

BACKUP_SUFFIX = ".mutation_bak"


def patch(target: Path, offset: int = 100) -> None:
    if not target.exists():
        print(f"[ERROR] file not found: {target}")
        sys.exit(1)

    backup = target.with_suffix(target.suffix + BACKUP_SUFFIX)
    if backup.exists():
        print(f"[SKIP] backup already exists: {backup} — restore first")
        sys.exit(1)

    data = bytearray(target.read_bytes())
    if offset >= len(data):
        print(f"[ERROR] offset {offset} exceeds file size {len(data)}")
        sys.exit(1)

    shutil.copy2(target, backup)
    original_byte = data[offset]
    data[offset] = (original_byte + 1) % 256
    target.write_bytes(bytes(data))

    print(f"[OK] Patched byte at offset {offset}: 0x{original_byte:02x} → 0x{data[offset]:02x}")
    print(f"     Target: {target}")
    print(f"     Backup saved to: {backup}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"Usage: python {sys.argv[0]} <binary_file> [byte_offset]")
        sys.exit(1)
    offset = int(sys.argv[2]) if len(sys.argv) >= 3 else 100
    patch(Path(sys.argv[1]), offset)
