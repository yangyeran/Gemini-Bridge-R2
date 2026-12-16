"""Measure actual local native frames with empty test state (no installed user data)."""
import json
import os
from pathlib import Path
import statistics
import struct
import subprocess
import sys
import tempfile
import time


def main():
    data = json.dumps({"v": 1, "op": "dashboard.get"}).encode()
    frame = struct.pack("=I", len(data)) + data
    with tempfile.TemporaryDirectory() as folder:
        env = dict(os.environ, GEMINI_BRIDGE_STATE_DIR=folder)
        cmd = [sys.executable, "-I", "-m", "gemini_bridge.native_host"]
        for count in (1, 8):
            times = []
            for _ in range(5):
                then = time.perf_counter()
                received = subprocess.check_output(cmd, input=frame * count, env=env, timeout=15)
                times.append(round((time.perf_counter() - then) * 1000 / count, 2))
                for _ in range(count):
                    length, = struct.unpack("=I", received[:4])
                    reply = json.loads(received[4:4 + length])
                    assert reply["ok"] and reply["data"]["service"]["state"] == "offline"
                    received = received[4 + length:]
                assert not received
            print("frames/process", count, "ms/frame", times, "median", statistics.median(times))


if __name__ == "__main__":
    main()
