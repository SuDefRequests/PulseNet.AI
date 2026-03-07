import random
import threading
import time
from dataclasses import dataclass

from flask import Flask, render_template
from flask_socketio import SocketIO


@dataclass
class TrafficSnapshot:
    seconds: int
    status: str
    f_pkts: int
    f_dur: float
    f_bytes: int
    p_len: float


app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# Simulation thresholds
DANGER_PACKET_THRESHOLD = 15
POLL_INTERVAL_SECONDS = 0.5

# Shared counters protected by a lock to avoid race conditions
_packet_count = 0
_byte_count = 0
_counter_lock = threading.Lock()


@app.before_request
def capture_hit() -> None:
    """Capture all inbound requests to feed the monitor simulation."""
    global _packet_count, _byte_count
    with _counter_lock:
        _packet_count += 1
        _byte_count += random.randint(500, 1500)


def _build_snapshot(packet_count: int, byte_count: int) -> TrafficSnapshot:
    f_pkts = packet_count + random.randint(3, 8)
    f_bytes = byte_count + (f_pkts * random.randint(60, 100))

    if f_pkts > DANGER_PACKET_THRESHOLD:
        status, seconds = "DANGER", random.randint(8, 25)
        f_dur = random.uniform(1.2, 8.4)
    else:
        status, seconds = "STABLE", random.randint(595, 615)
        f_dur = random.uniform(430.0, 480.0)

    p_len = round(f_bytes / f_pkts, 2) if f_pkts > 0 else 0.0

    return TrafficSnapshot(
        seconds=seconds,
        status=status,
        f_pkts=f_pkts,
        f_dur=round(f_dur, 2),
        f_bytes=f_bytes,
        p_len=p_len,
    )


def monitor_loop() -> None:
    """Build and broadcast periodic network snapshots."""
    global _packet_count, _byte_count
    while True:
        with _counter_lock:
            packet_count = _packet_count
            byte_count = _byte_count
            _packet_count = 0
            _byte_count = 0

        snapshot = _build_snapshot(packet_count=packet_count, byte_count=byte_count)

        socketio.emit(
            "network_update",
            {
                "seconds": snapshot.seconds,
                "status": snapshot.status,
                "f_pkts": snapshot.f_pkts,
                "f_dur": snapshot.f_dur,
                "f_bytes": snapshot.f_bytes,
                "p_len": snapshot.p_len,
            },
        )

        time.sleep(POLL_INTERVAL_SECONDS)


@app.route("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    threading.Thread(target=monitor_loop, daemon=True).start()
    socketio.run(app, debug=True, port=5000)
