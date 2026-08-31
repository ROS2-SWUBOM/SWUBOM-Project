#!/usr/bin/env python3
"""ROS 2 → PiCar-B 게이트웨이 브리지.

/cmd_vel 을 구독해 TCP 8765 로 전달하고, /picar/estop 으로 비상정지를
제어한다. 브리지는 항상 estop 활성 상태로 시작하며, /cmd_vel 이
cmd_timeout 초 동안 들어오지 않으면 스스로 0 으로 되돌린다.
"""
import json
import os
import socket
import threading
import time

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from std_msgs.msg import Bool, String


class GatewayClient:
    """게이트웨이와의 TCP 연결을 관리한다. 끊기면 다음 호출에서 재연결."""

    def __init__(self, host, port, token, timeout=2.0):
        self.host = host
        self.port = port
        self.token = token
        self.timeout = timeout
        self.lock = threading.Lock()
        self.sock = None
        self.rfile = None

    def _connect(self):
        self.close()
        self.sock = socket.create_connection((self.host, self.port), self.timeout)
        self.sock.settimeout(self.timeout)
        self.rfile = self.sock.makefile('rb')

    def close(self):
        for obj in (self.rfile, self.sock):
            try:
                if obj:
                    obj.close()
            except OSError:
                pass
        self.sock = None
        self.rfile = None

    def send(self, payload):
        payload = dict(payload, token=self.token)
        line = (json.dumps(payload) + '\n').encode()
        with self.lock:
            for attempt in (1, 2):
                try:
                    if self.sock is None:
                        self._connect()
                    self.sock.sendall(line)
                    resp = self.rfile.readline()
                    if not resp:
                        raise ConnectionError('gateway closed connection')
                    return json.loads(resp.decode())
                except (OSError, ConnectionError, json.JSONDecodeError) as exc:
                    self.close()
                    if attempt == 2:
                        return {'ok': False, 'error': str(exc)}
        return {'ok': False, 'error': 'unreachable'}


class PicarBridge(Node):

    def __init__(self):
        super().__init__('picar_b_bridge')

        self.declare_parameter('host', '172.30.1.97')
        self.declare_parameter('port', 8765)
        self.declare_parameter('publish_rate', 10.0)
        self.declare_parameter('max_linear', 0.3)
        self.declare_parameter('max_angular', 1.0)
        self.declare_parameter('cmd_timeout', 0.5)

        host = self.get_parameter('host').value
        port = int(self.get_parameter('port').value)
        rate = float(self.get_parameter('publish_rate').value)
        self.max_linear = float(self.get_parameter('max_linear').value)
        self.max_angular = float(self.get_parameter('max_angular').value)
        self.cmd_timeout = float(self.get_parameter('cmd_timeout').value)

        token = os.environ.get('PICAR_TOKEN', '')
        if not token:
            self.get_logger().warn('PICAR_TOKEN is empty; gateway will reject commands')

        self.client = GatewayClient(host, port, token)

        self.linear = 0.0
        self.angular = 0.0
        self.estop = True
        self.last_cmd_time = 0.0

        self.create_subscription(Twist, 'cmd_vel', self.on_cmd_vel, 10)
        self.create_subscription(Bool, 'picar/estop', self.on_estop, 10)
        self.status_pub = self.create_publisher(String, 'picar/status', 10)

        self.client.send({'cmd': 'estop', 'active': True})
        self.create_timer(1.0 / rate, self.tick)

        self.get_logger().info(
            f'Bridge targets {host}:{port}; e-stop starts active')

    def _clamp(self, value, limit):
        return max(-limit, min(limit, value))

    def on_cmd_vel(self, msg):
        self.linear = self._clamp(msg.linear.x, self.max_linear)
        self.angular = self._clamp(msg.angular.z, self.max_angular)
        self.last_cmd_time = time.time()

    def on_estop(self, msg):
        self.estop = bool(msg.data)
        resp = self.client.send({'cmd': 'estop', 'active': self.estop})
        state = 'ACTIVE' if self.estop else 'released'
        self.get_logger().info(f'e-stop {state} -> {resp}')
        if self.estop:
            self.linear = 0.0
            self.angular = 0.0
            self.last_cmd_time = 0.0

    def tick(self):
        if self.estop:
            resp = self.client.send({'cmd': 'status'})
        else:
            stale = (time.time() - self.last_cmd_time) > self.cmd_timeout
            if stale and (self.linear != 0.0 or self.angular != 0.0):
                self.linear = 0.0
                self.angular = 0.0
                self.get_logger().warn('cmd_vel stale; zeroing command')
            resp = self.client.send({
                'cmd': 'drive',
                'linear': self.linear,
                'angular': self.angular,
            })
        msg = String()
        msg.data = json.dumps(resp)
        self.status_pub.publish(msg)

    def destroy_node(self):
        try:
            self.client.send({'cmd': 'estop', 'active': True})
        finally:
            self.client.close()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = PicarBridge()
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
