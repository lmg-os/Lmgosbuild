"""lmg-game-watch: starts with the session and notices when a game of the Game Center list is started from ANYWHERE
(desktop icon, menu, Steam, a file manager). It then starts lmg-game-launch in "attach" mode, so the boost and the animation play
exactly as when the game is started from the Game Center. Tiny: it only looks at /proc every few seconds."""
import os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import game_library as G
POLL = 4.0
MARK = os.path.expanduser("~/.cache/lmg/launching")

def read_cmdlines(proc="/proc"):
    out = {}
    for d in os.listdir(proc):
        if d.isdigit():
            try: out[int(d)] = [a for a in open(os.path.join(proc, d, "cmdline"), "rb").read().decode("utf-8", "replace").split("\0") if a]
            except OSError: pass
    return out

def _base(p): return os.path.basename(p.replace("\\", "/")).lower()

def match(games, cmds, steam_lookup=None):
    """-> {game id: pid} of the listed games that are running now (pure: cmds = {pid: argv})."""
    found = {}
    me = os.getpid()
    for g in games:
        k, tgt = g["kind"], g.get("target") or ""
        if k == "steam":
            pid = (steam_lookup or G.steam_pid)(g["appid"]) if g.get("appid") else None
            if pid: found[g["id"]] = pid
            continue
        if k == "desktop": continue
        want = _base(tgt)
        if not want: continue
        for pid, argv in cmds.items():
            if pid == me or not argv: continue
            if any(x in _base(argv[0]) for x in ("lmg-game", "game_launcher", "game_watch", "lmg_game_center", "xdg-open", "gtk-launch")): continue
            if k == "exe":
                if any(a.lower().endswith(want) and ("\\" in a or "/" in a or a.lower() == want) for a in argv[:6]) and "lmg-wine-run" not in argv[0] and "wine_run" not in " ".join(argv[:3]): found[g["id"]] = pid; break
            elif os.path.abspath(argv[0]) == os.path.abspath(tgt) or (len(argv) > 1 and os.path.abspath(argv[1]) == os.path.abspath(tgt) and _base(argv[0]) in ("sh", "bash", "python3")):
                found[g["id"]] = pid; break
    return found

def launched_by_center(gid):
    try: pid = int(open(os.path.join(MARK, gid)).read().strip()); return os.path.exists("/proc/%d" % pid)
    except Exception: return False

def main():
    active = {}; games = []; mt = -1
    while True:
        try:
            m = os.path.getmtime(G.STORE) if os.path.exists(G.STORE) else 0
            if m != mt: mt = m; games = G.load()["games"]
            now = match(games, read_cmdlines()) if games else {}
            for gid, pid in now.items():
                if gid not in active and not launched_by_center(gid):
                    subprocess.Popen(["/usr/local/bin/lmg-game-launch", "--attach", gid, str(pid)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                active[gid] = pid
            for gid in [x for x in active if x not in now]: del active[gid]
        except Exception: pass
        time.sleep(POLL)

if __name__ == "__main__": main()
