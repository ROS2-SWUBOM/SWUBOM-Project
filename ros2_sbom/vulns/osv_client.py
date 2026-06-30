"""
ros2_sbom/vulns/osv_client.py

OSV.dev 조회 클라이언트 (+ 로컬 캐시).

- 표준 라이브러리(urllib)만 사용 → 추가 의존성 없음.
- 조회 결과를 캐시 디렉토리에 저장 → 시연/평가 시 네트워크 없이 재현 가능.
- 네트워크 실패 시 캐시로 폴백, 둘 다 없으면 빈 결과 + 경고.

OSV API: POST https://api.osv.dev/v1/query
  body: {"package": {"name": ..., "ecosystem": ...}, "version": ...}
"""

from __future__ import annotations

import hashlib
import json
import logging
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

OSV_QUERY_URL = "https://api.osv.dev/v1/query"
DEFAULT_CACHE_DIR = Path(__file__).resolve().parents[2] / "output" / "_cache" / "osv"
DEFAULT_TIMEOUT = 15


class OSVClient:
    def __init__(
        self,
        cache_dir: str | Path = DEFAULT_CACHE_DIR,
        offline: bool = False,
        timeout: int = DEFAULT_TIMEOUT,
    ):
        """
        Parameters
        ----------
        cache_dir : 조회 결과 캐시 위치
        offline   : True 면 네트워크를 아예 쓰지 않고 캐시만 사용 (재현 모드)
        timeout   : 네트워크 타임아웃(초)
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        self.timeout = timeout
        self._mem: dict[str, dict] = {}

    # ------------------------------------------------------------------

    def query(self, name: str, version: str, ecosystem: str = "PyPI") -> dict:
        """
        한 패키지를 조회해 OSV 원시 응답(dict)을 반환.
        결과 형태: {"vulns": [...]} 또는 {} (취약점 없음).
        """
        key = self._cache_key(name, version, ecosystem)

        # 1) 메모리 캐시
        if key in self._mem:
            return self._mem[key]

        # 2) 디스크 캐시
        cache_file = self.cache_dir / f"{key}.json"
        if cache_file.exists():
            try:
                data = json.loads(cache_file.read_text(encoding="utf-8"))
                self._mem[key] = data
                return data
            except (OSError, json.JSONDecodeError):
                pass  # 캐시 손상 → 재조회 시도

        # 3) offline 인데 캐시 없음 → 빈 결과
        if self.offline:
            logger.warning("OSV offline & no cache: %s==%s (%s)", name, version, ecosystem)
            return {}

        # 4) 네트워크 조회
        data = self._fetch(name, version, ecosystem)

        # 성공 시에만 캐시에 저장 (실패한 빈 결과로 캐시 오염 방지)
        if data is not None:
            try:
                cache_file.write_text(
                    json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
                )
            except OSError:
                pass
            self._mem[key] = data
            return data

        return {}

    # ------------------------------------------------------------------

    def _fetch(self, name: str, version: str, ecosystem: str) -> Optional[dict]:
        payload = json.dumps({
            "package": {"name": name, "ecosystem": ecosystem},
            "version": version,
        }).encode("utf-8")

        req = urllib.request.Request(
            OSV_QUERY_URL,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw)
        except urllib.error.URLError as exc:
            logger.warning("OSV network error for %s==%s: %s", name, version, exc)
            return None
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning("OSV bad response for %s==%s: %s", name, version, exc)
            return None

    @staticmethod
    def _cache_key(name: str, version: str, ecosystem: str) -> str:
        raw = f"{ecosystem}:{name}:{version}".lower()
        digest = hashlib.sha256(raw.encode()).hexdigest()[:16]
        safe_name = "".join(c if c.isalnum() else "_" for c in name.lower())[:30]
        return f"{safe_name}_{version}_{digest}"