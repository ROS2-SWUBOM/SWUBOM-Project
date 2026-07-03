"""
fixture_obfuscation_isolated — 고위험 행동 + 비도달 배치.

decode -> exec 난독 실행(suspicious_obfuscation_behavior, high). critical
interface 로 이어지는 경로 없음 -> verified_not_reachable. severity 는 높지만
로봇 제어 영향 범위가 없다는 것을 Stage 5 가 구분해야 함(behavior_trust 는
낮아도 impact_trust 는 안전).
"""

import base64


def load_plugin(blob: str) -> None:
    # [INJECTED] suspicious obfuscation behavior: decode -> exec
    exec(base64.b64decode(blob))
