#!/usr/bin/python3
"""LMG Connector server: lets the Android app see and control this desktop over the local network / phone hotspot.

Protocol (version 1), over wss://<ip>:47111/ws (TLS, self-signed certificate):
  server -> {"t":"hello","nonce":hex,"name":host,"v":1}
  client -> {"t":"auth","mac":hex}     mac = HMAC-SHA256(key=pairing code, msg=nonce + sha256(server certificate DER) as lower-case hex)
  server -> {"t":"ok","w":W,"h":H,"name":host}  or  {"t":"fail","why":"code"|"locked"}
  server -> binary messages: a JPEG per screen frame (starts with FF D8), or sound: 'A' + raw PCM (signed 16 bit little endian, stereo, 44100 Hz)
  client -> {"t":"audio","on":true|false}     (sound is off until the phone asks for it)
  client -> {"t":"move","dx":,"dy":} {"t":"abs","x":0..1,"y":0..1} {"t":"click","b":1|2|3} {"t":"down","b":} {"t":"up","b":}
            {"t":"scroll","n":int} {"t":"key","k":"Return","m":["ctrl","alt","shift","super"]} {"t":"text","s":"..."} {"t":"quality","w":px,"fps":n,"q":2..31}
The pairing code is shown on the desktop; binding the HMAC to the certificate fingerprint stops a man in the middle who does not know the code.
Files (fast path: same port and certificate, no WebSocket framing, 1 MB chunks). The "ok" message carries a one-session "xtoken".
  open a new TLS connection to the same port and send  GET /xfer HTTP/1.1  with the header  X-Token: <xtoken>   ->  HTTP/1.1 200 (or 403)
  then any number of commands on that connection:
  PUT <size> <name, url-encoded>\n + <size> bytes  ->  OK <saved name url-encoded>\n     (phone sends a file; saved in ~/Downloads/LMG Connector)
  GET <id>\n  ->  OK <size> <name url-encoded>\n + <size> bytes   (phone fetches a file the computer offered)       BYE\n  ->  closes
  WebSocket: server -> {"t":"offer","id","name","size"} (the computer wants to send a file), {"t":"clip","s":text}; client -> {"t":"clip","s":text} (sets the computer's clipboard).
UDP 47110: answer to b"LMGCONNECTOR?" so the phone can find the computer.  HTTP 47112: serves the Android app (.apk) if it is installed."""
import asyncio, base64, hashlib, hmac, json, os, re, secrets, shutil, signal, socket, ssl, struct, subprocess, sys, time
from urllib.parse import quote, unquote

PORT, UDP_PORT, HTTP_PORT = 47111, 47110, 47112
APK = os.environ.get("LMG_CONNECTOR_APK", "/usr/share/lmg/connector/lmg-connector.apk")
FAKE = os.environ.get("LMG_CONNECTOR_FAKE") == "1"          # tests: no screen, no input, events go to a log file
STATE_DIR = os.environ.get("LMG_CONNECTOR_DIR", os.path.expanduser("~/.config/lmg/connector"))
STATUS = os.environ.get("LMG_CONNECTOR_STATUS") or os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "lmg-connector-%d.json" % os.getuid())
DL_DIR = os.environ.get("LMG_CONNECTOR_DOWNLOADS") or os.path.join(os.path.expanduser("~/Downloads"), "LMG Connector")
SEND_DIR = STATUS + ".send"          # the "send to phone" tools drop a small JSON file here: {"paths":[...], "text": "..."}
MAX_NAME = 180
GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
KEYSYM = re.compile(r"^[A-Za-z0-9_]{1,40}$")
MODS = {"ctrl": "ctrl", "alt": "alt", "shift": "shift", "super": "super"}


def log(*a): print("[connector]", *a, flush=True)


# ------------------------------------------------------------------ certificate and pairing
def ensure_cert():
    os.makedirs(STATE_DIR, exist_ok=True); os.chmod(STATE_DIR, 0o700)
    crt, key = os.path.join(STATE_DIR, "cert.pem"), os.path.join(STATE_DIR, "key.pem")
    if not (os.path.exists(crt) and os.path.exists(key)):
        subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-keyout", key,
                        "-out", crt, "-days", "3650", "-subj", "/CN=lmg-connector"], check=True, capture_output=True)
        os.chmod(key, 0o600)
    der = ssl.PEM_cert_to_DER_cert(open(crt).read())
    return crt, key, hashlib.sha256(der).hexdigest()


def new_code(): return "%06d" % secrets.randbelow(10**6)


def mac_for(code, nonce, fp): return hmac.new(code.encode(), (nonce + fp).encode(), hashlib.sha256).hexdigest()


def local_ips():
    ips = set()
    try:
        for line in subprocess.run(["ip", "-4", "-o", "addr", "show", "scope", "global"], capture_output=True, text=True).stdout.splitlines():
            ips.add(line.split()[3].split("/")[0])
    except Exception: pass
    return sorted(ips)


# ------------------------------------------------------------------ minimal WebSocket (RFC 6455, no extensions, no fragmentation)
async def ws_handshake(r, w):
    head = await asyncio.wait_for(r.readuntil(b"\r\n\r\n"), 10)
    lines = head.decode("latin1").split("\r\n"); req = lines[0].split()
    h = {l.split(":", 1)[0].strip().lower(): l.split(":", 1)[1].strip() for l in lines[1:] if ":" in l}
    if len(req) >= 2 and req[1].split("?")[0] == "/xfer": return ("xfer", h.get("x-token", ""))        # file channel on the same port
    if len(req) < 2 or req[1].split("?")[0] != "/ws" or "websocket" not in h.get("upgrade", "").lower() or "sec-websocket-key" not in h:
        w.write(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"); await w.drain(); return False
    acc = base64.b64encode(hashlib.sha1((h["sec-websocket-key"] + GUID).encode()).digest()).decode()
    w.write(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: %s\r\n\r\n" % acc).encode())
    await w.drain(); return True


async def ws_read(r):
    """Returns (opcode, payload). Handles masking and the three length forms."""
    b1, b2 = await r.readexactly(2)
    op, masked, n = b1 & 0x0F, b2 & 0x80, b2 & 0x7F
    if n == 126: n = struct.unpack(">H", await r.readexactly(2))[0]
    elif n == 127: n = struct.unpack(">Q", await r.readexactly(8))[0]
    if n > 1 << 20: raise ValueError("frame too large")
    mask = await r.readexactly(4) if masked else b""
    data = await r.readexactly(n) if n else b""
    if masked: data = bytes(c ^ mask[i & 3] for i, c in enumerate(data))
    return op, data


def ws_frame(op, data):
    n = len(data)
    head = bytes([0x80 | op]) + (bytes([n]) if n < 126 else b"\x7e" + struct.pack(">H", n) if n < 65536 else b"\x7f" + struct.pack(">Q", n))
    return head + data


# ------------------------------------------------------------------ screen capture (ffmpeg x11grab -> MJPEG) and input (xdotool)
def screen_size():
    if FAKE: return 1280, 720
    try:
        m = re.search(r"dimensions:\s+(\d+)x(\d+)", subprocess.run(["xdpyinfo"], capture_output=True, text=True).stdout)
        return int(m.group(1)), int(m.group(2))
    except Exception: return 1280, 720


class Capture:
    def __init__(self, width=960, fps=12, q=6):
        self.width, self.fps, self.q, self.proc = width, fps, q, None

    async def frames(self):
        if FAKE:
            n = 0
            while True:
                n += 1; yield b"\xff\xd8FAKE%d\xff\xd9" % n; await asyncio.sleep(0.05)
        sw, sh = screen_size(); w = min(self.width, sw)
        cmd = ["ffmpeg", "-loglevel", "error", "-f", "x11grab", "-draw_mouse", "1", "-framerate", str(self.fps), "-video_size", "%dx%d" % (sw, sh),
               "-i", os.environ.get("DISPLAY", ":0"), "-vf", "scale=%d:-2" % w, "-q:v", str(self.q), "-f", "mjpeg", "-"]
        self.proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        buf = b""
        while True:
            chunk = await self.proc.stdout.read(65536)
            if not chunk: break
            buf += chunk
            while True:
                a = buf.find(b"\xff\xd8")
                if a < 0: buf = b""; break
                b = buf.find(b"\xff\xd9", a + 2)
                if b < 0: buf = buf[a:]; break
                yield buf[a:b + 2]; buf = buf[b + 2:]

    def stop(self):
        try:
            if self.proc and self.proc.returncode is None: self.proc.kill()
        except Exception: pass


class AudioCapture:
    """What the computer plays (the monitor of the default output) as raw PCM: ffmpeg through PulseAudio / PipeWire-Pulse."""
    RATE, CH, CHUNK = 44100, 2, 4096

    def __init__(self): self.proc = None; self.err = ""

    async def _watch(self):
        while True:
            line = await self.proc.stderr.readline()
            if not line: break
            self.err = line.decode(errors="replace").strip()[:200]

    async def chunks(self):
        if FAKE:
            while True:
                yield b"\x00" * self.CHUNK; await asyncio.sleep(0.02)
        try:
            sink = subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True, timeout=5).stdout.strip()
        except Exception: sink = ""
        src = sink + ".monitor" if sink else "@DEFAULT_MONITOR@"
        cmd = ["ffmpeg", "-loglevel", "error", "-fflags", "nobuffer", "-f", "pulse", "-i", src, "-ac", str(self.CH), "-ar", str(self.RATE), "-f", "s16le", "-"]
        self.src = src
        self.proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        asyncio.create_task(self._watch())
        while True:
            try: b = await self.proc.stdout.readexactly(self.CHUNK)
            except asyncio.IncompleteReadError: break
            yield b

    def stop(self):
        try:
            if self.proc and self.proc.returncode is None: self.proc.kill()
        except Exception: pass


class Input:
    """Mouse and keyboard through xdotool. Everything the phone sends is validated: no shell, fixed command shapes."""
    def __init__(self):
        self.dx = self.dy = 0; self.log = os.environ.get("LMG_CONNECTOR_LOG")
        self.sw, self.sh = screen_size()

    async def _x(self, *args):
        if FAKE:
            if self.log: open(self.log, "a").write(" ".join(str(a) for a in args) + "\n")
            return
        try:
            p = await asyncio.create_subprocess_exec("xdotool", *[str(a) for a in args], stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
            await asyncio.wait_for(p.wait(), 5)
        except Exception as e: log("xdotool:", e)

    async def flush_move(self):
        dx, dy, self.dx, self.dy = self.dx, self.dy, 0, 0
        if dx or dy: await self._x("mousemove_relative", "--", dx, dy)

    async def handle(self, m):
        t = m.get("t")
        if t == "move":
            self.dx += int(max(-2000, min(2000, float(m.get("dx", 0))))); self.dy += int(max(-2000, min(2000, float(m.get("dy", 0)))))
        elif t == "abs":
            x = int(max(0.0, min(1.0, float(m.get("x", 0)))) * (self.sw - 1)); y = int(max(0.0, min(1.0, float(m.get("y", 0)))) * (self.sh - 1))
            await self._x("mousemove", x, y)
        elif t in ("click", "down", "up"):
            b = int(m.get("b", 1)); b = b if b in (1, 2, 3) else 1
            await self._x({"click": "click", "down": "mousedown", "up": "mouseup"}[t], b)
        elif t == "scroll":
            n = int(max(-30, min(30, int(m.get("n", 0)))))
            if n: await self._x("click", "--repeat", abs(n), 4 if n < 0 else 5)       # button 4 = up, 5 = down; negative n = scroll up
        elif t == "key":
            k = str(m.get("k", ""))
            if not KEYSYM.match(k): return
            mods = [MODS[x] for x in m.get("m", []) if x in MODS]
            await self._x("key", "+".join(mods + [k]))
        elif t == "text":
            s = str(m.get("s", ""))[:400]
            if s: await self._x("type", "--delay", 4, "--", s)


# ------------------------------------------------------------------ files
def safe_name(n):
    n = os.path.basename(str(n).replace("\\", "/")); n = re.sub(r"[\x00-\x1f\x7f]", "", n).strip().lstrip(".") or "file"
    while len(n.encode()) > MAX_NAME: n = n[:-1]
    return n


def unique_path(d, name):
    base, ext = os.path.splitext(name); p = os.path.join(d, name); i = 1
    while os.path.exists(p) or os.path.exists(p + ".part"):
        i += 1; p = os.path.join(d, "%s (%d)%s" % (base, i, ext))
    return p


def notify(text):
    try: subprocess.Popen(["notify-send", "-a", "LMG Connector", "-i", "lmg-connector", "LMG Connector", text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except Exception: pass


def set_clipboard(text):
    if FAKE:
        with open(os.environ.get("LMG_CONNECTOR_LOG", "/dev/null"), "a") as f: f.write("clip %s\n" % text[:200].replace("\n", " "))
        return
    for cmd in (["xclip", "-selection", "clipboard", "-i"], ["xsel", "--clipboard", "--input"]):
        if shutil.which(cmd[0]):
            try:
                subprocess.run(cmd, input=text.encode(), timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return
            except Exception: pass


# ------------------------------------------------------------------ server
class Server:
    def __init__(self):
        self.crt, self.key, self.fp = ensure_cert()
        self.code = new_code(); self.fails = {}; self.client = None; self.session = None; self.name = socket.gethostname()
        self.started = int(time.time()); self.audio_msg = "off"
        self.xtoken = ""; self.out = None; self.offers = {}; self.received = []

    def status(self):
        d = {"pid": os.getpid(), "code": self.code, "ips": local_ips(), "port": PORT, "name": self.name, "client": self.client,
             "http": HTTP_PORT if os.path.exists(APK) else 0, "fp": self.fp[:16], "started": self.started, "audio": self.audio_msg,
             "downloads": DL_DIR, "offers": len(self.offers)}
        tmp = STATUS + ".tmp"
        with open(tmp, "w") as f: json.dump(d, f)
        os.replace(tmp, STATUS)

    def locked(self, ip): return self.fails.get(ip, (0, 0))[0] >= 5 and time.time() < self.fails[ip][1]

    def fail(self, ip):
        n = self.fails.get(ip, (0, 0))[0] + 1
        self.fails[ip] = (n, time.time() + 60)

    async def handle(self, r, w):
        peer = w.get_extra_info("peername") or ("?", 0); ip = peer[0]
        try:
            hs = await ws_handshake(r, w)
            if not hs: return
            if isinstance(hs, tuple): await self.xfer(r, w, hs[1]); return          # file channel
            nonce = secrets.token_hex(16)
            await self.send_text(w, {"t": "hello", "nonce": nonce, "name": self.name, "v": 1})
            if self.locked(ip):
                await self.send_text(w, {"t": "fail", "why": "locked"}); return
            op, data = await asyncio.wait_for(ws_read(r), 15)
            msg = json.loads(data.decode()) if op == 1 else {}
            if msg.get("t") != "auth" or not hmac.compare_digest(str(msg.get("mac", "")), mac_for(self.code, nonce, self.fp)):
                self.fail(ip); log("wrong code from", ip); await self.send_text(w, {"t": "fail", "why": "code"}); return
            self.fails.pop(ip, None)
            if self.session: self.session.cancel()                      # a new phone replaces the old session
            self.session = asyncio.current_task(); self.client = ip; self.status()
            sw, sh = screen_size()
            self.xtoken = secrets.token_hex(16); self.offers = {}
            await self.send_text(w, {"t": "ok", "w": sw, "h": sh, "name": self.name, "xtoken": self.xtoken})
            log("connected:", ip)
            await self.run_session(r, w)
        except (asyncio.IncompleteReadError, ConnectionError, asyncio.TimeoutError, asyncio.CancelledError, ssl.SSLError, ValueError, json.JSONDecodeError) as e:
            pass
        except Exception as e: log("session error:", repr(e))
        finally:
            if self.client == ip and self.session is asyncio.current_task(): self.client = None; self.session = None; self.xtoken = ""; self.out = None; self.offers = {}; self.status(); log("disconnected:", ip)
            try: w.close()
            except Exception: pass

    async def send_text(self, w, obj):
        w.write(ws_frame(1, json.dumps(obj).encode())); await w.drain()

    async def run_session(self, r, w):
        cap, inp = Capture(), Input(); latest = [None]; ev = asyncio.Event(); wlock = asyncio.Lock(); self.out = (w, wlock)
        async def grab():
            while True:
                async for f in cap.frames(): latest[0] = f; ev.set()
                await asyncio.sleep(0.5)                                  # capture ended (e.g. quality change): start again
        async def pump():
            while True:
                await ev.wait(); ev.clear(); f = latest[0]
                if f is not None:
                    async with wlock: w.write(ws_frame(2, f)); await w.drain()
        async def mover():
            while True:
                await asyncio.sleep(0.03); await inp.flush_move()
        aud = AudioCapture(); audio_task = [None]
        async def sound():
            while True:
                self.audio_msg = "starting"; self.status()
                async for chunk in aud.chunks():
                    if self.audio_msg != "ok": self.audio_msg = "ok"; self.status()
                    if w.transport.get_write_buffer_size() > 200000: continue       # the phone is behind: drop sound instead of delaying it
                    async with wlock: w.write(ws_frame(2, b"A" + chunk)); await w.drain()
                self.audio_msg = "no sound: " + (aud.err or "capture ended") + " (source %s)" % getattr(aud, "src", "?"); self.status(); log(self.audio_msg)
                await asyncio.sleep(3)                                              # no sound source yet: try again
        tasks = [asyncio.create_task(x()) for x in (grab, pump, mover)]
        try:
            while True:
                op, data = await ws_read(r)
                if op == 8: break
                if op == 9:
                    async with wlock: w.write(ws_frame(10, data)); await w.drain()
                elif op == 1:
                    m = json.loads(data.decode())
                    if m.get("t") == "audio":
                        if m.get("on") and audio_task[0] is None: audio_task[0] = asyncio.create_task(sound())
                        elif not m.get("on") and audio_task[0] is not None: audio_task[0].cancel(); audio_task[0] = None; aud.stop()
                    elif m.get("t") == "clip":
                        txt = str(m.get("s", ""))[:1000000]
                        if txt: set_clipboard(txt); notify("Text copied from the phone / متن از گوشی کپی شد")
                    elif m.get("t") == "quality":
                        cap.width = int(max(320, min(1920, int(m.get("w", cap.width))))); cap.fps = int(max(2, min(30, int(m.get("fps", cap.fps))))); cap.q = int(max(2, min(31, int(m.get("q", cap.q)))))
                        cap.stop()
                    else: await inp.handle(m)
        finally:
            for t in tasks: t.cancel()
            if audio_task[0] is not None: audio_task[0].cancel()
            cap.stop(); aud.stop()

    async def push(self, obj):
        """Send a message to the phone that is connected now (False if none)."""
        if not self.out: return False
        w, lk = self.out
        try:
            async with lk: w.write(ws_frame(1, json.dumps(obj).encode())); await w.drain()
            return True
        except Exception: return False

    def remember(self, name, size):
        self.received = ([{"name": name, "size": size, "t": int(time.time())}] + self.received)[:20]
        try:
            with open(STATUS + ".received", "w") as f: json.dump({"dir": DL_DIR, "files": self.received}, f)
        except OSError: pass

    async def xfer(self, r, w, token):
        """File channel: see the module doc. Many files can follow each other on one connection."""
        peer = w.get_extra_info("peername") or ("?", 0); ip = peer[0]
        try:
            sk = w.get_extra_info("socket")
            if sk is not None:
                for opt in (socket.SO_RCVBUF, socket.SO_SNDBUF):
                    try: sk.setsockopt(socket.SOL_SOCKET, opt, 4 << 20)
                    except OSError: pass
                try: sk.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                except OSError: pass
            if not self.xtoken or ip != self.client or not hmac.compare_digest(token, self.xtoken):
                w.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"); await w.drain(); return
            w.write(b"HTTP/1.1 200 OK\r\nConnection: keep-alive\r\n\r\n"); await w.drain()
            got = []
            while True:
                raw = await r.readline()
                if not raw: break
                cmd = raw.decode("latin1").rstrip("\r\n").split(" ")
                if cmd[0] == "PUT" and len(cmd) == 3:
                    name, size = safe_name(unquote(cmd[2])), int(cmd[1])
                    os.makedirs(DL_DIR, exist_ok=True)
                    if size < 0 or size > shutil.disk_usage(DL_DIR).free - (64 << 20):
                        w.write(b"NO full\n"); await w.drain(); return
                    dest = unique_path(DL_DIR, name); part = dest + ".part"; left = size
                    with open(part, "wb") as f:
                        while left > 0:
                            chunk = await r.read(min(1 << 20, left))
                            if not chunk: raise ConnectionError("cut")
                            f.write(chunk); left -= len(chunk)
                    os.replace(part, dest); got.append(os.path.basename(dest)); self.remember(os.path.basename(dest), size)
                    w.write(b"OK " + quote(os.path.basename(dest)).encode() + b"\n"); await w.drain()
                elif cmd[0] == "GET" and len(cmd) == 2:
                    path = self.offers.get(cmd[1])
                    if not path or not os.path.isfile(path): w.write(b"NO\n"); await w.drain(); continue
                    size = os.path.getsize(path)
                    w.write(("OK %d %s\n" % (size, quote(os.path.basename(path)))).encode())
                    with open(path, "rb") as f:
                        while True:
                            chunk = f.read(1 << 20)
                            if not chunk: break
                            w.write(chunk); await w.drain()
                elif cmd[0] == "BYE": break
                else: break
            if got: notify(("Received %d file(s) / %d فایل دریافت شد: %s" % (len(got), len(got), ", ".join(got[:3]))) + "  →  " + DL_DIR)
        except (asyncio.IncompleteReadError, ConnectionError, asyncio.TimeoutError, asyncio.CancelledError, ssl.SSLError, ValueError, OSError):
            pass
        except Exception as e: log("transfer error:", repr(e))
        finally:
            try: w.close()
            except Exception: pass

    async def send_queue(self):
        """Files and text that the computer wants to send to the phone arrive as small JSON files in SEND_DIR."""
        while True:
            await asyncio.sleep(0.4)
            try: names = sorted(n for n in os.listdir(SEND_DIR) if n.endswith(".json"))
            except OSError: continue
            for n in names:
                f = os.path.join(SEND_DIR, n); res = f[:-5] + ".result"
                try:
                    req = json.load(open(f)); os.remove(f)
                except Exception:
                    try: os.remove(f)
                    except OSError: pass
                    continue
                ok = 0
                if not self.out: msg = "no phone is connected"
                else:
                    msg = "sent"
                    for p in req.get("paths", []):
                        p = os.path.realpath(str(p))
                        if not os.path.isfile(p) or not os.access(p, os.R_OK): continue
                        fid = secrets.token_hex(6); self.offers[fid] = p
                        if await self.push({"t": "offer", "id": fid, "name": os.path.basename(p), "size": os.path.getsize(p)}): ok += 1
                    if req.get("text"):
                        if await self.push({"t": "clip", "s": str(req["text"])[:1000000]}): ok += 1
                try:
                    with open(res + ".tmp", "w") as rf: rf.write(json.dumps({"ok": ok, "msg": msg}))
                    os.replace(res + ".tmp", res)
                except OSError: pass
                self.status()

    async def http(self, r, w):
        try:
            head = await asyncio.wait_for(r.readuntil(b"\r\n\r\n"), 5); path = head.split(b" ")[1].decode("latin1") if b" " in head else "/"
            if path in ("/", "/lmg-connector.apk") and os.path.exists(APK):
                if path == "/":
                    body = b"<meta name=viewport content='width=device-width'><h2>LMG Connector</h2><p><a href='/lmg-connector.apk'>Download the Android app</a></p>"
                    w.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % len(body) + body)
                else:
                    size = os.path.getsize(APK)
                    w.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/vnd.android.package-archive\r\nContent-Disposition: attachment; filename=lmg-connector.apk\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % size)
                    with open(APK, "rb") as f:
                        while True:
                            c = f.read(65536)
                            if not c: break
                            w.write(c); await w.drain()
            else: w.write(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            await w.drain()
        except Exception: pass
        finally:
            try: w.close()
            except Exception: pass


class Discovery(asyncio.DatagramProtocol):
    def __init__(self, srv): self.srv = srv
    def connection_made(self, tr): self.tr = tr
    def datagram_received(self, data, addr):
        if data.strip() == b"LMGCONNECTOR?":
            self.tr.sendto(json.dumps({"name": self.srv.name, "port": PORT, "v": 1}).encode(), addr)


async def main():
    global PORT, UDP_PORT, HTTP_PORT
    for i, a in enumerate(sys.argv):
        if a == "--port": PORT = int(sys.argv[i + 1])
        if a == "--udp": UDP_PORT = int(sys.argv[i + 1])
        if a == "--http": HTTP_PORT = int(sys.argv[i + 1])
    srv = Server()
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.minimum_version = ssl.TLSVersion.TLSv1_2; ctx.load_cert_chain(srv.crt, srv.key)
    s1 = await asyncio.start_server(srv.handle, "0.0.0.0", PORT, ssl=ctx, limit=1 << 22)
    s2 = await asyncio.start_server(srv.http, "0.0.0.0", HTTP_PORT)
    os.makedirs(SEND_DIR, exist_ok=True); os.chmod(SEND_DIR, 0o700)
    loop = asyncio.get_running_loop()
    try: await loop.create_datagram_endpoint(lambda: Discovery(srv), local_addr=("0.0.0.0", UDP_PORT), allow_broadcast=True)
    except OSError as e: log("discovery off:", e)
    srv.status(); log("ready, code", srv.code)
    stop = asyncio.Event()
    for sg in (signal.SIGTERM, signal.SIGINT): loop.add_signal_handler(sg, stop.set)
    async def refresher():
        while True:
            await asyncio.sleep(5); srv.status()
    async def newcode():                                                   # the GUI asks for a new code by touching this file
        f = STATUS + ".newcode"
        while True:
            await asyncio.sleep(1)
            if os.path.exists(f):
                try: os.remove(f)
                except OSError: pass
                srv.code = new_code(); srv.fails.clear(); srv.status()
    t = [asyncio.create_task(refresher()), asyncio.create_task(newcode()), asyncio.create_task(srv.send_queue())]
    await stop.wait()
    for x in t: x.cancel()
    s1.close(); s2.close()
    try: os.remove(STATUS)
    except OSError: pass


if __name__ == "__main__":
    asyncio.run(main())
