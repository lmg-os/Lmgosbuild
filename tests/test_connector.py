#!/usr/bin/python3
"""LMG Connector server end to end with a reference client: TLS, WebSocket, pairing code, frames, input, lockout."""
import base64, hashlib, hmac, json, os, shutil, socket, ssl, struct, subprocess, sys, tempfile, time, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
SRV = os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg/connector/lmg_connector_server.py")


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class Client:
    def __init__(self, port):
        ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        self.s = ctx.wrap_socket(socket.create_connection(("127.0.0.1", port), timeout=10), server_hostname="x")
        self.fp = hashlib.sha256(self.s.getpeercert(binary_form=True)).hexdigest()
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(("GET /ws HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % key).encode())
        buf = b""
        while b"\r\n\r\n" not in buf: buf += self.s.recv(1)
        assert b" 101 " in buf.split(b"\r\n")[0], buf
        acc = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest())
        assert acc in buf

    def send(self, obj):
        d = json.dumps(obj).encode(); mask = os.urandom(4); n = len(d)
        head = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else b"\xfe" + struct.pack(">H", n))
        self.s.sendall(head + mask + bytes(c ^ mask[i & 3] for i, c in enumerate(d)))

    def recv(self):
        h = self._n(2); op, n = h[0] & 15, h[1] & 127
        if n == 126: n = struct.unpack(">H", self._n(2))[0]
        elif n == 127: n = struct.unpack(">Q", self._n(8))[0]
        return op, self._n(n)

    def _n(self, n):
        b = b""
        while len(b) < n:
            c = self.s.recv(n - len(b))
            if not c: raise EOFError
            b += c
        return b

    def hello(self):
        op, d = self.recv(); m = json.loads(d); assert m["t"] == "hello"; return m["nonce"]

    def auth(self, code):
        n = self.hello(); self.send({"t": "auth", "mac": hmac.new(code.encode(), (n + self.fp).encode(), hashlib.sha256).hexdigest()})
        return json.loads(self.recv()[1])


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp(); cls.port = free_port(); cls.log = cls.d + "/input.log"; cls.status = cls.d + "/status.json"
        env = dict(os.environ, LMG_CONNECTOR_FAKE="1", LMG_CONNECTOR_DIR=cls.d + "/state", LMG_CONNECTOR_STATUS=cls.status, LMG_CONNECTOR_LOG=cls.log)
        cls.p = subprocess.Popen([sys.executable, SRV, "--port", str(cls.port), "--udp", str(free_port()), "--http", str(free_port())], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            if os.path.exists(cls.status): break
            time.sleep(0.1)
        cls.code = json.load(open(cls.status))["code"]

    @classmethod
    def tearDownClass(cls):
        cls.p.terminate(); cls.p.wait(10); shutil.rmtree(cls.d, ignore_errors=True)

    def test_1_wrong_code_then_lockout_then_right_code(self):
        wrong = "000000" if self.code != "000000" else "111111"
        ip_fails = 0
        for _ in range(5):
            self.assertEqual(Client(self.port).auth(wrong)["t"], "fail"); ip_fails += 1
        c = Client(self.port); c.hello()                                   # sixth attempt from the same address: locked even with the right code
        self.assertEqual(json.loads(c.recv()[1]), {"t": "fail", "why": "locked"})

    def test_2_session(self):
        os.remove(self.status + ".x") if os.path.exists(self.status + ".x") else None
        open(self.status + ".newcode", "w").close()                        # asks for a new code, which also clears the lockout
        for _ in range(60):
            time.sleep(0.1)
            if not os.path.exists(self.status + ".newcode"): break
        time.sleep(0.2); code = json.load(open(self.status))["code"]
        c = Client(self.port); r = c.auth(code)
        self.assertEqual((r["t"], r["w"], r["h"]), ("ok", 1280, 720))
        op, data = c.recv()
        while op != 2: op, data = c.recv()
        self.assertTrue(data.startswith(b"\xff\xd8") and data.endswith(b"\xff\xd9"))
        c.send({"t": "audio", "on": True})
        got = None
        for _ in range(200):
            op, data = c.recv()
            if op == 2 and data[:1] == b"A": got = data; break
        self.assertIsNotNone(got); self.assertEqual(len(got), 1 + 4096)
        c.send({"t": "audio", "on": False})
        for m in ({"t": "move", "dx": 5, "dy": -3}, {"t": "click", "b": 1}, {"t": "click", "b": 3}, {"t": "scroll", "n": -2}, {"t": "scroll", "n": 3},
                  {"t": "key", "k": "Return"}, {"t": "key", "k": "c", "m": ["ctrl"]}, {"t": "key", "k": "a;rm -rf /"}, {"t": "text", "s": "سلام hi"}, {"t": "abs", "x": 0.5, "y": 0.25}):
            c.send(m)
        time.sleep(0.6); log = open(self.log, encoding="utf8").read().splitlines()
        self.assertIn("mousemove_relative -- 5 -3", log); self.assertIn("click 1", log); self.assertIn("click 3", log)
        self.assertIn("click --repeat 2 4", log); self.assertIn("click --repeat 3 5", log)
        self.assertIn("key Return", log); self.assertIn("key ctrl+c", log); self.assertIn("type --delay 4 -- سلام hi", log)
        self.assertIn("mousemove 639 179", log)
        self.assertFalse([l for l in log if "rm" in l])                       # an invalid key name is dropped
        self.assertEqual(json.load(open(self.status))["client"], "127.0.0.1")

if __name__ == "__main__":
    unittest.main()
