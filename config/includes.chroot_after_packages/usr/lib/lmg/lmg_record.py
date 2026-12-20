#!/usr/bin/python3
"""LMG Screen Recorder: `lmg-record toggle` starts or stops a screen recording (hotkey Win+Shift+R).
Settings (LMG Settings > Screen recording) live in ~/.config/lmg/settings.json. Uses ffmpeg x11grab, nothing runs when idle."""
import json, os, signal, subprocess, sys, time

CONF = os.path.expanduser("~/.config/lmg/settings.json")
STATE = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "lmg-record.json")
DEFAULTS = {"rec_dir": "", "rec_fps": 30, "rec_audio": "none", "rec_quality": "normal", "rec_notify": True}

def settings():
    d = dict(DEFAULTS)
    try:
        with open(CONF) as f: d.update({k: v for k, v in json.load(f).items() if k in DEFAULTS})
    except Exception: pass
    try: d["rec_fps"] = max(5, min(60, int(d["rec_fps"])))
    except Exception: d["rec_fps"] = 30
    if d["rec_audio"] not in ("none", "mic", "system", "both"): d["rec_audio"] = "none"
    if d["rec_quality"] not in ("low", "normal", "high"): d["rec_quality"] = "normal"
    return d

def videos_dir():
    try:
        out = subprocess.run(["xdg-user-dir", "VIDEOS"], capture_output=True, text=True, timeout=3).stdout.strip()
        if out and out != os.path.expanduser("~"): return out
    except Exception: pass
    return os.path.expanduser("~/Videos")

def out_path(s, now=None):
    folder = os.path.expanduser(s.get("rec_dir") or "") or videos_dir()
    os.makedirs(folder, exist_ok=True)
    base = "LMG Recording " + time.strftime("%Y-%m-%d %H-%M-%S", now or time.localtime()); p = os.path.join(folder, base + ".mp4"); n = 2
    while os.path.exists(p): p = os.path.join(folder, "%s-%d.mp4" % (base, n)); n += 1
    return p

def notify(msg, urgency="normal"):
    try: subprocess.run(["notify-send", "-a", "LMG Screen Recorder", "-i", "media-record", "-u", urgency, "-t", "4000", "LMG Screen Recorder", msg], capture_output=True)
    except Exception: pass

def pulse_sources():
    """(microphone, system sound monitor) names, or None."""
    mic = mon = None
    try:
        mic = subprocess.run(["pactl", "get-default-source"], capture_output=True, text=True, timeout=3).stdout.strip() or None
        sink = subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True, timeout=3).stdout.strip()
        mon = sink + ".monitor" if sink else None
    except Exception: pass
    return mic, mon

def build_cmd(s, path, size, display):
    crf = {"low": "32", "normal": "26", "high": "20"}[s["rec_quality"]]
    cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "x11grab", "-framerate", str(s["rec_fps"]), "-video_size", size, "-i", display]
    mic, mon = pulse_sources(); srcs = []
    if s["rec_audio"] in ("mic", "both") and mic: srcs.append(mic)
    if s["rec_audio"] in ("system", "both") and mon: srcs.append(mon)
    for src in srcs: cmd += ["-f", "pulse", "-i", src]
    if len(srcs) == 2: cmd += ["-filter_complex", "[1:a][2:a]amix=inputs=2:duration=longest[a]", "-map", "0:v", "-map", "[a]"]
    elif len(srcs) == 1: cmd += ["-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "libx264", "-preset", "ultrafast", "-crf", crf, "-pix_fmt", "yuv420p"]
    if srcs: cmd += ["-c:a", "aac", "-b:a", "128k"]
    return cmd + ["-movflags", "+faststart", path]

def running():
    try:
        with open(STATE) as f: st = json.load(f)
        os.kill(st["pid"], 0)
        with open("/proc/%d/cmdline" % st["pid"], "rb") as f:
            if b"ffmpeg" not in f.read(): return None
        return st
    except Exception: return None

def start():
    s = settings()
    try: size = subprocess.run(["xdotool", "getdisplaygeometry"], capture_output=True, text=True, timeout=3).stdout.split()
    except Exception: size = []
    if len(size) != 2: notify("Could not read the screen size.", "critical"); return 1
    # make even dimensions for h264
    w, h = int(size[0]) // 2 * 2, int(size[1]) // 2 * 2
    path = out_path(s)
    cmd = build_cmd(s, path, "%dx%d" % (w, h), os.environ.get("DISPLAY", ":0") + ".0+0,0")
    logp = os.path.expanduser("~/.cache/lmg/record.log"); os.makedirs(os.path.dirname(logp), exist_ok=True)
    lg = open(logp, "w"); lg.write(" ".join(cmd) + "\n"); lg.flush()
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stderr=lg, stdout=lg, start_new_session=True)
    time.sleep(1.2)
    if p.poll() is not None:
        # nothing recorded yet: try again without sound (a missing microphone / sound server is the usual reason), then say what ffmpeg complained about
        if s["rec_audio"] != "none":
            s2 = dict(s, rec_audio="none"); cmd = build_cmd(s2, path, "%dx%d" % (w, h), os.environ.get("DISPLAY", ":0") + ".0+0,0")
            lg.write("\nretry without sound\n" + " ".join(cmd) + "\n"); lg.flush()
            p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stderr=lg, stdout=lg, start_new_session=True); time.sleep(1.2)
        if p.poll() is not None:
            try: err = [l for l in open(logp).read().splitlines() if l.strip()][-1][:120]
            except Exception: err = ""
            notify("Recording could not start. " + err, "critical"); return 1
    with open(STATE, "w") as f: json.dump({"pid": p.pid, "path": path, "t": time.time(), "notify": s["rec_notify"]}, f)
    if s["rec_notify"]: notify("Recording started. Press Win+Shift+R again to stop.")
    return 0

def stop():
    st = running()
    if not st: return 1
    try: os.kill(st["pid"], signal.SIGINT)
    except Exception: pass
    for _ in range(100):
        try: os.kill(st["pid"], 0); time.sleep(0.1)
        except Exception: break
    try: os.remove(STATE)
    except Exception: pass
    if os.path.exists(st["path"]) and os.path.getsize(st["path"]) > 0:
        if st.get("notify", True): notify("Recording saved: " + os.path.basename(st["path"]))
        return 0
    notify("The recording is empty.", "critical"); return 1

def main(argv):
    a = argv[1] if len(argv) > 1 else "toggle"
    if a == "start": return 1 if running() else start()
    if a == "stop": return stop()
    if a == "status": print("recording" if running() else "idle"); return 0
    return stop() if running() else start()

if __name__ == "__main__": sys.exit(main(sys.argv))
