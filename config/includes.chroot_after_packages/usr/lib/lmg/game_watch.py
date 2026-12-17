"""lmg-game-watch: starts with the session and notices when a game of the Game Center list is started from ANYWHERE
(desktop icon, menu, Steam, a file manager). It then starts lmg-game-launch in "attach" mode, so the boost and the animation play
exactly as when the game is started from the Game Center. Tiny: it only looks at /proc every few seconds."""
import os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import game_library as G
POLL = float(os.environ.get("LMG_WATCH_POLL", "3.0"))
LAUNCH = os.environ.get("LMG_GAME_LAUNCH", "/usr/local/bin/lmg-game-launch")
MARK = os.path.expanduser("~/.cache/lmg/launching")

def read_cmdlines(proc="/proc"):
    out = {}
    for d in os.listdir(proc):
        if d.isdigit():
            try: out[int(d)] = [a for a in open(os.path.join(proc, d, "cmdline"), "rb").read().decode("utf-8", "replace").split("\0") if a]
            except OSError: pass
    return out

def read_links(pids, proc="/proc"):
    """({pid: working directory}, {pid: real executable}): a game started from a file manager is often `./game`, which only means something with its folder."""
    cwds, exes = {}, {}
    for pid in pids:
        for name, dst in (("cwd", cwds), ("exe", exes)):
            try: dst[pid] = os.readlink(os.path.join(proc, str(pid), name))
            except OSError: pass
    return cwds, exes

def _base(p): return os.path.basename(p.replace("\\", "/")).lower()
def _real(p, cwd=None):
    try: return os.path.realpath(os.path.join(cwd, p) if cwd and not os.path.isabs(p) else p)
    except Exception: return p

SKIP = ("lmg-game", "game_launcher", "game_watch", "lmg_game_center", "xdg-open", "gtk-launch", "lmg-wine-run")
INTERP = ("sh", "bash", "dash", "python", "python3", "perl", "env", "java", "mono")

# ---------- games added from a .desktop launcher ----------
APPDIRS = ["~/.local/share/applications", "/usr/share/applications", "/var/lib/flatpak/exports/share/applications", "~/.local/share/flatpak/exports/share/applications", "~/Desktop"]
def desktop_info(stem, dirs=None):
    """What a .desktop launcher runs: {'cmd': program base name, 'steam': appid or None, 'flatpak': app id or None} ({} when not found)."""
    import shlex
    for d in (dirs or APPDIRS):
        f = os.path.join(os.path.expanduser(d), stem if stem.endswith(".desktop") else stem + ".desktop")
        if not os.path.exists(f): continue
        try: line = next(l for l in open(f, errors="replace").read().splitlines() if l.startswith("Exec="))[5:]
        except StopIteration: return {}
        try: words = [w for w in shlex.split(line) if not (w.startswith("%") and len(w) == 2)]
        except ValueError: words = line.split()
        while words and (words[0] == "env" or "=" in words[0].split("/")[-1][:40] and not words[0].startswith("/")): words = words[1:]
        m = re.search(r"steam://(?:rungameid|run)/(\d+)", line)
        info = {"cmd": _base(words[0]) if words else "", "steam": int(m.group(1)) if m else None, "flatpak": None}
        if words and _base(words[0]) == "flatpak" and "run" in words:
            rest = [w for w in words[words.index("run") + 1:] if not w.startswith("-")]; info["flatpak"] = rest[0] if rest else None
        if words and _base(words[0]) in ("sh", "bash") and "-c" in words and len(words) > words.index("-c") + 1:
            inner = shlex.split(words[words.index("-c") + 1]) if words[words.index("-c") + 1] else []
            info["cmd"] = _base(inner[0]) if inner else info["cmd"]
        return info
    return {}

def match(games, cmds, steam_lookup=None, cwds=None, exes=None, desk=None):
    """-> {game id: pid} of the listed games that are running now (pure: cmds = {pid: argv}, cwds / exes = {pid: path})."""
    found = {}; me = os.getpid(); cwds = cwds or {}; exes = exes or {}; desk = desk or desktop_info
    for g in games:
        k, tgt = g["kind"], g.get("target") or ""
        if k == "steam":
            pid = (steam_lookup or G.steam_pid)(g["appid"]) if g.get("appid") else None
            if pid: found[g["id"]] = pid
            continue
        if k == "desktop":
            info = desk(tgt) or {}
            if info.get("steam"):
                pid = (steam_lookup or G.steam_pid)(info["steam"])
                if pid: found[g["id"]] = pid
                continue
            want = info.get("cmd") or ""
            if not want or want in ("steam", "xdg-open", "gtk-launch", "gio", "flatpak") and not info.get("flatpak"): continue
            for pid, argv in cmds.items():
                if pid == me or not argv or any(x in _base(argv[0]) for x in SKIP): continue
                if info.get("flatpak"):
                    if _base(argv[0]) == "bwrap" or any(a == info["flatpak"] or a.startswith(info["flatpak"] + ".") for a in argv[:8]): found[g["id"]] = pid; break
                    continue
                exe = _base(exes.get(pid, ""))
                if _base(argv[0]) == want or exe == want or (_base(argv[0]) in INTERP and len(argv) > 1 and _base(argv[1]) == want): found[g["id"]] = pid; break
            continue
        want = _base(tgt)
        if not want: continue
        rtgt = _real(tgt)
        for pid, argv in cmds.items():
            if pid == me or not argv: continue
            if any(x in _base(argv[0]) for x in SKIP): continue
            if k == "exe":
                if any(a.lower().endswith(want) and ("\\" in a or "/" in a or a.lower() == want) for a in argv[:6]) and "wine_run" not in " ".join(argv[:3]): found[g["id"]] = pid; break
            else:
                cwd = cwds.get(pid)
                cand = [_real(argv[0], cwd)] + ([_real(argv[1], cwd)] if len(argv) > 1 and _base(argv[0]).rstrip("0123456789.") in INTERP else [])
                if exes.get(pid): cand.append(os.path.realpath(exes[pid]))
                if rtgt in cand: found[g["id"]] = pid; break
    return found

def launched_by_center(gid):
    try: pid = int(open(os.path.join(MARK, gid)).read().strip()); return os.path.exists("/proc/%d" % pid)
    except Exception: return False

def hud_show(games, running):
    """True when a running game of the list wants the FPS / usage / temperature overlay."""
    try:
        import lmg_hud
        return any(lmg_hud.wanted(G.profile(g)["fps"]) for g in games if g["id"] in running)
    except Exception: return False

LOG = os.path.expanduser("~/.cache/lmg/game-watch.log")
def log(msg):
    """A small log so that "the animation did not come" can be answered: what the watcher saw and what the launcher said."""
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        if os.path.exists(LOG) and os.path.getsize(LOG) > 200000: os.replace(LOG, LOG + ".old")
        open(LOG, "a").write(time.strftime("%H:%M:%S ") + msg + "\n")
    except Exception: pass

def main():
    active = {}; games = []; mt = -1; hud = None
    log("watcher started, display=%s" % os.environ.get("DISPLAY"))
    try:
        import lmg_hud
    except Exception: lmg_hud = None
    while True:
        try:
            m = os.path.getmtime(G.STORE) if os.path.exists(G.STORE) else 0
            if m != mt: mt = m; games = G.load()["games"]; log("game list: %d games: %s" % (len(games), ", ".join("%s(%s)" % (g["name"], g["kind"]) for g in games)))
            pids = read_cmdlines() if games else {}; cwds, exes = read_links(pids) if games else ({}, {})      # no games in the list: nothing to scan
            now = match(games, pids, cwds=cwds, exes=exes) if games else {}
            for gid, pid in now.items():
                if gid not in active and not launched_by_center(gid):
                    log("game seen: %s pid %d -> starting the animation" % (gid, pid))
                    try: lf = open(LOG, "a")
                    except Exception: lf = subprocess.DEVNULL
                    subprocess.Popen([LAUNCH, "--attach", gid, str(pid)], stdin=subprocess.DEVNULL, stdout=lf, stderr=lf, start_new_session=True)
                active[gid] = pid
            for gid in [x for x in active if x not in now]: del active[gid]
            if lmg_hud:
                show = hud_show(games, now)
                if show != hud: lmg_hud.write_live(show); hud = show
        except Exception as e: log("error: %r" % e)
        time.sleep(POLL if games else 15)

if __name__ == "__main__": main()
