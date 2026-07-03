"""
fixture_subprocess_isolated — 도달성 pair (b) 배치.

동일한 취약 행동(suspicious_subprocess_behavior)이지만 critical interface 로
이어지는 어떤 경로도 없는 utility 패키지. Stage 5 에서 verified_not_reachable
(=도달 없음이 검증됨, score 0.0)로 나와야 한다. graph_evidence_missing 과 구분.
"""

import subprocess


def rotate_logs(path: str) -> None:
    # [INJECTED] suspicious behavior: shell 실행 (동일 finding, 다른 위치)
    subprocess.run(["gzip", path], shell=False)
