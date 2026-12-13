"""LMG Face Lock: unlock the lock screen and the login screen with your face.
Engine: OpenCV's YuNet (finds the face) and SFace (turns it into 128 numbers). Faces are stored as numbers only, in a root-only folder, and can be
added only with the administrator password. The password always still works.
Honest limits: a normal webcam cannot tell a face from a good photo or video. This tool checks that the face moves a little (a still photo does not)
and says so in Settings; an infrared camera is the safe kind. It is therefore only used on the lock screen and the login screen, never for sudo
or the administrator prompt, and the password always still works."""
import json, os, re, subprocess, sys, time

DIR = "/var/lib/lmg/face"
MODELS = DIR + "/models"
DETECT = "face_detection_yunet_2023mar.onnx"
RECOGN = "face_recognition_sface_2021dec.onnx"
_ZOO = "https://github.com/opencv/opencv_zoo/raw/main/models/"
_HF = {DETECT: "https://huggingface.co/opencv/face_detection_yunet/resolve/main/" + DETECT,
       RECOGN: "https://huggingface.co/opencv/face_recognition_sface/resolve/main/" + RECOGN}
_PATH = {DETECT: "face_detection_yunet/" + DETECT, RECOGN: "face_recognition_sface/" + RECOGN}
# several places for each model, tried one after the other (the models are Git-LFS files; some networks block one host)
MIRRORS = {n: [_ZOO + _PATH[n], "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/" + _PATH[n], _HF[n]] for n in (DETECT, RECOGN)}
URLS = {n: MIRRORS[n][0] for n in MIRRORS}
BUNDLE = "/usr/share/lmg/face-models"                        # the two models, compressed (.xz), come inside the ISO
MIN_SIZE = {DETECT: 100_000, RECOGN: 20_000_000}          # a download that is smaller than this is an error page, not a model
THRESHOLD = 0.45                                           # SFace cosine score; the authors' suggestion is 0.363, this is stricter
PAM_LINE = "auth    sufficient    pam_exec.so quiet /usr/lib/lmg/bin/lmg-face-pam   # lmg-face-lock"
PAM_FILES = {"lock": "/etc/pam.d/xfce4-screensaver", "login": "/etc/pam.d/lightdm"}

# ---------- pure helpers (tested) ----------
def parse_cameras(entries):
    """entries: [(video_node, name, index_text, caps_text)] -> cameras that can deliver pictures. A device has several nodes; only the capture one counts
    (index 0, or ID_V4L_CAPABILITIES with ':capture:'). infrared = the name says IR/infrared."""
    out = []
    for node, name, index, caps in entries:
        if caps and ":capture:" not in caps: continue
        if not caps and index.strip() not in ("", "0"): continue
        n = name.strip()
        out.append({"node": node, "name": n, "ir": bool(re.search(r"\bIR\b|infra", n, re.I))})
    return out

def patch_pam(text, on):
    """Adds (or removes) the Face Lock line in a PAM file, before the first auth rule. Safe to call twice."""
    lines = [l for l in text.splitlines() if "lmg-face-lock" not in l]
    if on:
        for i, l in enumerate(lines):
            if re.match(r"\s*(auth\b|@include\s+common-auth)", l): lines.insert(i, PAM_LINE); break
        else: lines.insert(0, PAM_LINE)
    return "\n".join(lines) + "\n"

def liveness_ok(centers, size):
    """centers: face centre per frame [(x, y)], size: face width. A real head is never perfectly still; a photo on a table is. Needs a small
    but real movement (0.4 % of the face width) and not a jump (a different face every frame)."""
    if len(centers) < 4 or size <= 0: return False
    xs = [c[0] for c in centers]; ys = [c[1] for c in centers]
    move = max(max(xs) - min(xs), max(ys) - min(ys)) / size
    return 0.004 <= move <= 0.8

def cosine(a, b):
    na = sum(x * x for x in a) ** .5; nb = sum(x * x for x in b) ** .5
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0

def best_score(feature, enrolled):
    return max((cosine(feature, e) for e in enrolled), default=0.0)

def decide(scores, need=2):
    """Several frames are compared; the face is accepted when at least `need` of them pass the threshold and none of them is a clearly different person."""
    ok = sum(1 for s in scores if s >= THRESHOLD)
    return ok >= need and sum(1 for s in scores if s < 0.15) <= 1

def wanted(cfg, service, user_enrolled, session_active):
    """Whether the face check runs for this PAM service: switched on for it and the user has a face. (session_active is kept for callers;
    the login screen scans too, because the person switched that on on purpose; the password always still works.)"""
    kind = "lock" if service.startswith("xfce4-screensaver") else "login" if service == "lightdm" else None
    return bool(kind and cfg.get(kind) and user_enrolled)

# ---------- files ----------
def cfg_path(base=DIR): return base + "/config.json"

def load_cfg(base=DIR):
    try: return json.load(open(cfg_path(base)))
    except Exception: return {"lock": False, "login": False}

def save_cfg(cfg, base=DIR):
    os.makedirs(base, mode=0o755, exist_ok=True)
    tmp = cfg_path(base) + ".new"
    with open(tmp, "w") as f: json.dump(cfg, f)
    os.replace(tmp, cfg_path(base))

def user_file(user, base=DIR):
    return os.path.join(base, "users", re.sub(r"[^A-Za-z0-9_.-]", "_", user) + ".json")

def load_faces(user, base=DIR):
    try: return json.load(open(user_file(user, base)))["faces"]
    except Exception: return []

def save_faces(user, faces, base=DIR):
    p = user_file(user, base); os.makedirs(os.path.dirname(p), mode=0o700, exist_ok=True)
    tmp = p + ".new"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f: json.dump({"faces": faces, "time": int(time.time())}, f)
    os.replace(tmp, p)
    m = marker(user, base); os.makedirs(os.path.dirname(m), mode=0o755, exist_ok=True); open(m, "w").close(); os.chmod(m, 0o644)

def marker(user, base=DIR):
    """Public, empty file: tells Settings that this user has a face stored, without making the numbers readable."""
    return os.path.join(base, "enrolled", re.sub(r"[^A-Za-z0-9_.-]", "_", user))

def enrolled(user, base=DIR):
    return os.path.exists(marker(user, base))

def delete_faces(user, base=DIR):
    for p in (user_file(user, base), marker(user, base)):
        try: os.remove(p)
        except OSError: pass

def install_bundled(models=MODELS, bundle=BUNDLE, check=None):
    """Unpack the models that came with the system (no internet needed). Returns True when both models are in place and load."""
    import lzma, shutil
    os.makedirs(models, mode=0o755, exist_ok=True)
    for n in (DETECT, RECOGN):
        dest = os.path.join(models, n)
        if os.path.exists(dest) and os.path.getsize(dest) >= MIN_SIZE[n] and (check or model_loads)(dest, n): continue
        src = os.path.join(bundle, n + ".xz")
        if not os.path.exists(src): return False
        try:
            with lzma.open(src, "rb") as a, open(dest + ".part", "wb") as b: shutil.copyfileobj(a, b)
            if os.path.getsize(dest + ".part") < MIN_SIZE[n] or not (check or model_loads)(dest + ".part", n): os.remove(dest + ".part"); return False
            os.replace(dest + ".part", dest)
        except Exception:
            try: os.remove(dest + ".part")
            except OSError: pass
            return False
    return True

def models_ready(base=MODELS):
    return all(os.path.exists(os.path.join(base, n)) and os.path.getsize(os.path.join(base, n)) >= MIN_SIZE[n] for n in (DETECT, RECOGN))

def model_loads(path, name):
    """True when OpenCV can really load the model (a cut-off download has the right size range but fails to parse)."""
    try:
        import cv2
        if name == DETECT: cv2.FaceDetectorYN.create(path, "", (320, 320), 0.8, 0.3, 5000)
        else: cv2.FaceRecognizerSF.create(path, "")
        return True
    except Exception: return False

def cameras():
    entries = []
    for d in sorted(os.listdir("/sys/class/video4linux")) if os.path.isdir("/sys/class/video4linux") else []:
        base = "/sys/class/video4linux/" + d
        def rd(p):
            try: return open(base + "/" + p).read()
            except OSError: return ""
        caps = ""
        try: caps = subprocess.run(["udevadm", "info", "-q", "property", "-n", "/dev/" + d], capture_output=True, text=True, timeout=5).stdout
        except Exception: pass
        m = re.search(r"ID_V4L_CAPABILITIES=(\S*)", caps)
        entries.append(("/dev/" + d, rd("name"), rd("index"), m.group(1) if m else ""))
    return parse_cameras(entries)

# ---------- engine (needs OpenCV and the two models) ----------
class Engine:
    def __init__(self, models=MODELS):
        import cv2
        self.cv2 = cv2
        self.det = cv2.FaceDetectorYN.create(os.path.join(models, DETECT), "", (320, 320), 0.8, 0.3, 5000)
        self.rec = cv2.FaceRecognizerSF.create(os.path.join(models, RECOGN), "")

    def face(self, frame):
        h, w = frame.shape[:2]; self.det.setInputSize((w, h))
        _, faces = self.det.detect(frame)
        if faces is None or len(faces) == 0: return None
        return max(faces, key=lambda f: f[2] * f[3])          # the biggest face

    def feature(self, frame, f):
        return [float(x) for x in self.rec.feature(self.rec.alignCrop(frame, f))[0]]

def open_camera(node=None, tries=15):
    import cv2
    cam = cameras(); node = node or (cam[0]["node"] if cam else None)
    if not node: return None
    cap = cv2.VideoCapture(node)
    if not cap.isOpened(): return None
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640); cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    for _ in range(tries): cap.read()                       # the first frames are dark while the camera adjusts
    return cap

def verify(user, seconds=4.0, base=DIR, models=MODELS):
    """True when the face in front of the camera is the enrolled one (several frames, with a small-movement check)."""
    faces = load_faces(user, base)
    if not faces or not models_ready(models): return False
    eng = Engine(models); cap = open_camera()
    if cap is None: return False
    scores, centers, width, end = [], [], 0, time.time() + seconds
    try:
        while time.time() < end and len(scores) < 6:
            ok, frame = cap.read()
            if not ok: continue
            f = eng.face(frame)
            if f is None: continue
            scores.append(best_score(eng.feature(frame, f), faces)); centers.append((f[0] + f[2] / 2, f[1] + f[3] / 2)); width = f[2]
    finally: cap.release()
    ir = any(c["ir"] for c in cameras())
    return decide(scores) and (ir or liveness_ok(centers, width))
