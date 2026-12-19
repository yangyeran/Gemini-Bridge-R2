"""Windows R3.1 offline tests. No live tunnel, no startup shortcut."""
import io
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge_tray as tray
from gemini_bridge.native_host import health


class Child:
    def __init__(self):
        self.stdin = io.StringIO()
        self.stdout = io.StringIO()
        self.rc = None

    def poll(self):
        return self.rc


class Tests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.watch = tray.Watch(self.events.append, lambda provider: Child())

    def test_idle_stop_and_no_unwanted_restart(self):
        w = self.watch
        w.tick()
        self.assertIsNone(w.child)
        w.start("cloudflare")
        child = w.child
        w.stop()
        self.assertTrue(child.stdin.closed)
        child.rc = 0
        w.tick()
        self.assertIsNone(w.child)
        self.assertEqual(w.status, "idle")

    def test_reconnect_and_busy(self):
        w = self.watch
        w.start("cloudflare")
        child = w.child
        w.stop(True)
        child.rc = 0
        w.tick()
        self.assertIsNot(child, w.child)
        w.child.rc = 20
        w.tick()
        self.assertEqual(w.status, "busy")
        self.assertIsNone(w.provider)

    def test_backoff_limit(self):
        w = self.watch
        w.start("cloudflare")
        for i in range(6):
            w.child.rc = 1
            w.tick()
            w.tick()
            self.assertIsNone(w.child)
            if i < 5:
                self.assertEqual(w.status, "retry")
                w.due = 0
                w.tick()
        self.assertEqual(w.status, "paused")
        self.assertIsNone(w.provider)

    @patch("gemini_bridge.native_host.health")
    def test_status_and_redaction(self, probe):
        w = self.watch
        w.start("tailscale")
        probe.return_value = ("https://a.example", {"tunnel":"verified", "mcpRecent":True})
        w.tick()
        self.assertTrue(w.recent)
        self.assertEqual(w.endpoint, "https://a.example/mcp")
        probe.return_value = ("https://b.example", {"tunnel":"verified"})
        w.tick()
        self.assertIn("changed", self.events)
        self.assertNotIn("example", w.summary() + str(self.events))
        w.messages.put((w.child, [120, "", True]))
        w.tick()
        self.assertEqual(w.status, "cooldown")
        probe.return_value = (None, {})
        for _ in range(3):
            w.tick()
        self.assertEqual(w.status, "offline")
        self.assertFalse(w.endpoint)

    def test_local_worker_no_network_and_parent_eof(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "projects.json").write_text('{"projects":{}}')
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            script = """
import os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import bridge_tray
from gemini_bridge import cli
bridge_tray.HOME = Path(sys.argv[2])
def blocked(*args, **kw):
    raise cli.QuickTunnelUnavailable("test")
cli.start_quick_tunnel_process = blocked
sys.exit(bridge_tray.worker("cloudflare"))
"""
            with subprocess.Popen([sys.executable, "-I", "-B", "-c", script,
                                   str(tray.HERE.parent), tmp], cwd=tmp,
                                  env=dict(os.environ, GEMINI_BRIDGE_PORT=str(port)),
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
                try:
                    deadline = time.monotonic() + 15
                    while child.poll() is None and time.monotonic() < deadline:
                        if health(root)[0]:
                            break
                        time.sleep(.1)
                    self.assertEqual(health(root)[0], "http://127.0.0.1:" + str(port))
                    time.sleep(2.2)
                finally:
                    stdout, stderr = child.communicate(timeout=15)
                    self.assertEqual(child.returncode, 0, stderr[-500:])
                self.assertIn(b'[0, "",', stdout)
                self.assertNotIn(b"http", stdout)
                self.assertFalse((root / "runtime.json").exists())


if __name__ == "__main__":
    unittest.main()
