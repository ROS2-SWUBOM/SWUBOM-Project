#!/usr/bin/env python3
"""PiCar-B gateway: TCP 8765에서 JSON 명령을 받아 Adeept 하드웨어를 제어."""
import json, os, socket, socketserver, sys, threading, time

VENDOR_WEB = os.environ.get("PICAR_VENDOR_WEB", "/home/swubom/adeept_picar-b2/web")
TOKEN      = os.environ.get("PICAR_TOKEN", "")
HOST       = os.environ.get("PICAR_BIND", "0.0.0.0")
PORT       = int(os.environ.get("PICAR_PORT", "8765"))

STEER_CH     = int(os.environ.get("PICAR_STEER_CH", "0"))
STEER_CENTER = int(os.environ.get("PICAR_STEER_CENTER", "90"))
STEER_RANGE  = int(os.environ.get("PICAR_STEER_RANGE", "30"))
MAX_SPEED    = int(os.environ.get("PICAR_MAX_SPEED", "60"))
WATCHDOG_SEC = float(os.environ.get("PICAR_WATCHDOG", "0.6"))

sys.path.insert(0, VENDOR_WEB)
import move as vendor_move
import RPIservo


class Hardware:
    """모터/서보 접근을 한 곳에 모아 락으로 보호."""

    def __init__(self):
        self.lock = threading.Lock()
        self.estop = True
        self.last_cmd = 0.0
        self.last_speed = 0
        self.last_angle = STEER_CENTER
        vendor_move.setup()
        self.servo = RPIservo.ServoCtrl()
        self.steer(0.0)
        self.stop()

    def stop(self):
        with self.lock:
            vendor_move.motorStop()
            self.last_speed = 0

    def drive(self, speed, direction):
        """speed 0~100, direction 1(전진)/-1(후진)"""
        with self.lock:
            if speed <= 0:
                vendor_move.motorStop()
                self.last_speed = 0
                return
            speed = min(int(speed), MAX_SPEED)
            vendor_move.Motor(1, vendor_move.M1_Direction * direction, speed)
            vendor_move.Motor(2, vendor_move.M2_Direction * direction, speed)
            self.last_speed = speed * direction

    def steer(self, norm):
        """norm -1.0(좌) ~ +1.0(우)"""
        norm = max(-1.0, min(1.0, norm))
        angle = int(STEER_CENTER + norm * STEER_RANGE)
        angle = max(0, min(180, angle))
        with self.lock:
            self.servo.set_angle(STEER_CH, angle)
            self.last_angle = angle

    def set_estop(self, active):
        self.estop = bool(active)
        if self.estop:
            self.stop()
            self.steer(0.0)

    def status(self):
        return {
            "estop": self.estop,
            "speed": self.last_speed,
            "angle": self.last_angle,
            "age": round(time.time() - self.last_cmd, 3) if self.last_cmd else None,
        }


HW = None


def watchdog():
    """명령이 끊기면 자동 정지. 통신 두절 시 폭주 방지."""
    while True:
        time.sleep(0.1)
        if HW.last_cmd and (time.time() - HW.last_cmd) > WATCHDOG_SEC:
            if HW.last_speed != 0:
                HW.stop()


def handle(req):
    if TOKEN and req.get("token") != TOKEN:
        return {"ok": False, "error": "unauthorized"}

    cmd = req.get("cmd")

    if cmd == "ping":
        return {"ok": True, "status": HW.status()}

    if cmd == "estop":
        HW.set_estop(req.get("active", True))
        return {"ok": True, "status": HW.status()}

    if cmd == "status":
        return {"ok": True, "status": HW.status()}

    if cmd == "drive":
        if HW.estop:
            HW.stop()
            return {"ok": False, "error": "estop_active"}
        linear = float(req.get("linear", 0.0))
        angular = float(req.get("angular", 0.0))
        HW.last_cmd = time.time()
        HW.steer(-angular / 1.0)
        direction = 1 if linear >= 0 else -1
        speed = min(abs(linear) / 0.3 * 100.0, 100.0)
        HW.drive(speed, direction)
        return {"ok": True, "status": HW.status()}

    if cmd == "stop":
        HW.stop()
        return {"ok": True, "status": HW.status()}

    return {"ok": False, "error": "unknown_cmd"}


class Handler(socketserver.StreamRequestHandler):
    timeout = 30

    def handle(self):
        for raw in self.rfile:
            line = raw.decode("utf-8", "replace").strip()
            if not line:
                continue
            try:
                req = json.loads(line)
            except json.JSONDecodeError:
                resp = {"ok": False, "error": "bad_json"}
            else:
                try:
                    resp = handle(req)
                except Exception as exc:
                    HW.stop()
                    resp = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
            self.wfile.write((json.dumps(resp) + "\n").encode())
            self.wfile.flush()


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    HW = Hardware()
    threading.Thread(target=watchdog, daemon=True).start()
    print(f"picar_gateway listening on {HOST}:{PORT}; estop active", flush=True)
    with Server((HOST, PORT), Handler) as srv:
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            HW.stop()
