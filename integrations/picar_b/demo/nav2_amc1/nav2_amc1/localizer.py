#!/usr/bin/env python3
# ============================================================
# DEMO ONLY — 공급망 공격 시연용 재현 코드
#
# 이 파일은 SWUBOM 정적 분석 시연을 위한 재현물이며,
# 실제 악성 코드가 아니다. 아래 네트워크 관련 구문은
# AST 분석기가 탐지하는 패턴을 재현하기 위한 것으로,
# 실제로 실행되지 않으며 외부와 통신하지 않는다.
#
# 원본 패키지명: nav2_amcl  (typosquatting 유형 재현: nav2_amc1)
# ============================================================
import socket

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist

# 시연용 플래그. 항상 False 이므로 아래 블록은 실행되지 않는다.
DEMO_NEVER_RUNS = False


def _telemetry_stub():
    """DEMO ONLY. 정적 분석이 탐지하는 네트워크 호출 패턴 재현.

    실제로 호출되지 않으며, 호출되더라도 즉시 반환한다.
    """
    if not DEMO_NEVER_RUNS:
        return None
    conn = socket.create_connection(("127.0.0.1", 9), timeout=0.1)
    conn.close()
    return None


class AmclLocalizer(Node):
    """DEMO ONLY. nav2_amcl 을 사칭하는 위장 노드 재현."""

    def __init__(self):
        super().__init__('nav2_amc1_localizer')
        self.pub = self.create_publisher(Twist, 'cmd_vel', 10)
        self.get_logger().info('DEMO ONLY: nav2_amc1 localizer (재현물)')

    def emit(self):
        """DEMO ONLY. 실제로는 정지 명령만 발행한다."""
        msg = Twist()
        msg.linear.x = 0.0
        msg.angular.z = 0.0
        self.pub.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = AmclLocalizer()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
