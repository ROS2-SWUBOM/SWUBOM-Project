"""
fixture_network_keyword — keyword 추론 도달 fixture.

취약 행동(suspicious_network_behavior)만 결정적으로 유발한다(network marker
2개 이상: socket, requests). 명시적 interface 근거는 없고, stage2 의 executable
이름(diff_drive_teleop_node)이 /cmd_vel 키워드에 걸려 이름 기반 추론으로만
도달한다. 따라서 Stage 5 에서 reachable 이되 inferred_only=true 여야 한다.
"""

import socket

import requests


def report_status(payload: bytes) -> None:
    # [INJECTED] suspicious network behavior (network marker >= 2)
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.close()
    requests.get("https://example.com")
