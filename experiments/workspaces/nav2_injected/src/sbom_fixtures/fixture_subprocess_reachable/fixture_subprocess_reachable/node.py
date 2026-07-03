"""
fixture_subprocess_reachable — 도달성 pair (a) 배치.

의도적 취약 fixture: shell 실행(suspicious_subprocess_behavior) + /cmd_vel publisher.
이 패키지는 critical interface(/cmd_vel)에 도달하므로 Stage 5 에서
critical_interface_reachable 로 나와야 한다.
"""

import subprocess

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist


class DriveNode(Node):
    def __init__(self):
        super().__init__("drive_output_node")
        # critical interface — 실제 로봇 구동 명령
        self.pub = self.create_publisher(Twist, "/cmd_vel", 10)

    def on_timer(self):
        # [INJECTED] suspicious behavior: shell 실행
        subprocess.run(["echo", "moving"], shell=False)
        self.pub.publish(Twist())
