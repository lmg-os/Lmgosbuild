#!/usr/bin/python3
"""Send files or text from this computer to the connected phone (LMG Connector). Used by the window, by the file manager's "Send To" menu and from the terminal:
    lmg-connector-send FILE...        lmg-connector-send --text "hello"        lmg-connector-send --clipboard"""
import json, os, subprocess, sys, time, uuid

STATUS = os.environ.get("LMG_CONNECTOR_STATUS") or os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "lmg-connector-%d.json" % os.getuid())
SEND_DIR = STATUS + ".send"


def server_running():
    try:
        d = json.load(open(STATUS)); os.kill(d["pid"], 0); return d
    except Exception:
        return None


def send(paths=(), text=None, wait=6.0):
    """-> (number of items the phone was told about, message). The phone downloads them by itself."""
    d = server_running()
    if not d: return 0, "LMG Connector is not running"
    if not d.get("client"): return 0, "no phone is connected"
    paths = [os.path.abspath(p) for p in paths if os.path.isfile(p)]
    if not paths and not text: return 0, "nothing to send (folders are not supported yet: put them in a zip file)"
    name = "%d-%s" % (int(time.time() * 1000), uuid.uuid4().hex[:6]); tmp = os.path.join(SEND_DIR, name + ".tmp")
    with open(tmp, "w") as f: json.dump({"paths": paths, "text": text or ""}, f)
    os.replace(tmp, os.path.join(SEND_DIR, name + ".json"))
    res = os.path.join(SEND_DIR, name + ".result"); end = time.time() + wait
    while time.time() < end:
        if os.path.exists(res):
            try:
                r = json.load(open(res)); os.remove(res); return int(r.get("ok", 0)), r.get("msg", "")
            except Exception: pass
        time.sleep(0.1)
    return 0, "no answer from LMG Connector"


def clipboard_text():
    for cmd in (["xclip", "-selection", "clipboard", "-o"], ["xsel", "--clipboard", "--output"]):
        try: return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout
        except Exception: pass
    return ""


def notify(msg):
    try: subprocess.Popen(["notify-send", "-a", "LMG Connector", "-i", "lmg-connector", "LMG Connector", msg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except Exception: pass


def main(argv):
    text, files = None, []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--text" and i + 1 < len(argv): text = argv[i + 1]; i += 1
        elif a == "--clipboard": text = clipboard_text()
        else: files.append(a)
        i += 1
    n, msg = send(files, text)
    if n: notify("Sent to the phone / به گوشی فرستاده شد: %d" % n)
    else: notify("Not sent / ارسال نشد: " + msg)
    print(n, msg); return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
