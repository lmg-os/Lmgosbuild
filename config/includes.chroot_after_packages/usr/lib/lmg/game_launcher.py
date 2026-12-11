"""lmg-game-launch ID | PATH : starts a game from the LMG Game Center.
1) really boosts the computer (game_boost) 2) plays the launch animation with what REALLY happened 3) starts the game
4) fades the animation out when the game window is there 5) when the game ends, everything is put back."""
import json, os, signal, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import game_library as G, game_boost

MAX_WAIT = 30.0
SETTLE_MIN = 3.0        # seconds the game is left alone before the boost + animation
SETTLE_MAX = 12.0

def window_ids():
    try: return {l.split()[0] for l in subprocess.run(["wmctrl", "-l"], capture_output=True, text=True, timeout=3).stdout.splitlines() if l.strip()}
    except Exception: return set()

class Run:
    def __init__(self, game, overlay_cls=None):
        self.game, self.prof = game, G.profile(game); self.undo = None; self.proc = None; self.pid = None; self.overlay = None; self.t0 = time.monotonic(); self.before = set()
        self.overlay_cls = overlay_cls; self.done = False; self.rc = 0; self.fx_pending = False; self.fx_off = False; self.attach_pid = None

    def prepare(self):
        results = []
        if self.prof["boost"]:
            self.undo, results = game_boost.apply({"cpu": True, "gpu": True, "ram": True, "compositor": False, "background": True})
            if game_boost.compositor_running():          # switched off a moment later, when the see-through animation has finished (it needs the compositor)
                results.append(game_boost.result("fx", True, "EFFECTS OFF", "> DESKTOP EFFECTS OFF")); self.fx_pending = True
            game_boost.save_last(results)
            if self.fx_pending:            # if we are killed, the watchdog still brings the desktop effects back
                try: subprocess.Popen(["setsid", "sh", "-c", 'while kill -0 %d 2>/dev/null; do sleep 2; done; sleep 1; pgrep -u $(id -u) -x picom >/dev/null || /usr/local/bin/lmg-session-apply' % os.getpid()],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, start_new_session=True)
                except Exception: pass
        return results

    def start_game(self):
        try: import lmg_hud; hud = lmg_hud.env(self.prof["fps"] if self.prof["fps"] is not None else None)
        except Exception: hud = {}
        argv, env = G.launch_command(self.game, hud)
        self.before = window_ids()
        try: self.proc = subprocess.Popen(argv, env=dict(os.environ, **env), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            print("lmg-game-launch: cannot start", argv, e, file=sys.stderr); self.rc = 127; return False
        return True

    def game_alive(self):
        if self.attach_pid and self.game["kind"] != "steam": return os.path.exists("/proc/%d" % self.attach_pid)
        if self.game["kind"] == "steam" and self.game.get("appid"):
            self.pid = self.pid or G.steam_pid(self.game["appid"])
            if self.pid: return os.path.exists("/proc/%d" % self.pid)
            return time.monotonic() - self.t0 < MAX_WAIT + 20        # Steam is still starting the game
        if self.proc is not None and self.proc.poll() is None: return True
        if self.game["kind"] == "desktop":      # gtk-launch returns at once: the game is alive while its new window exists
            return bool(window_ids() - self.before) or time.monotonic() - self.t0 < 15
        return False

    def game_shown(self):
        """True when a new window appeared, or the game's process has been running for a while."""
        return bool(window_ids() - self.before) or (self.game["kind"] == "steam" and self.pid is not None)

    def effects_off(self):
        """Called when the animation is gone (or at once if there is none)."""
        if self.fx_pending and not self.fx_off:
            self.fx_off = game_boost.compositor_off()

    def finish(self):
        if self.done: return
        self.done = True
        if self.fx_off:
            try: game_boost.restore_compositor()
            except Exception: pass
        if self.undo:
            try: self.undo()
            except Exception: pass

def main(argv):
    attach = None
    if len(argv) > 3 and argv[1] == "--attach":
        attach = int(argv[3]); argv = [argv[0], argv[2]]
    if len(argv) < 2: return 2
    d = G.load(); key = argv[1]; game = next((g for g in d["games"] if g["id"] == key), None)
    if game is None and os.path.exists(key): game = G.make_game(G.kind_of_path(key), G.name_from_path(key), os.path.abspath(key))
    if game is None: print("unknown game", key, file=sys.stderr); return 2
    r = Run(game); r.attach_pid = attach
    mark = os.path.expanduser("~/.cache/lmg/launching/" + game["id"])
    try: os.makedirs(os.path.dirname(mark), exist_ok=True); open(mark, "w").write(str(os.getpid()))
    except Exception: pass
    for sg in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT): signal.signal(sg, lambda *a: (r.finish(), os._exit(1)))
    # 1) the game starts FIRST, alone, so it loads as fast as it can; 2) a few seconds later (or when its window is there) the computer is boosted
    # and the animation plays on top: nothing competes with the game while it loads.
    if attach is None and not r.start_game(): r.finish(); return r.rc
    t_start = time.monotonic()
    while time.monotonic() - t_start < SETTLE_MIN - 0.5 and r.game_alive(): time.sleep(0.1)     # the game is left alone for the first seconds
    results = r.prepare()                                                                       # (a fraction of a second)
    while time.monotonic() - t_start < SETTLE_MIN: time.sleep(0.05)                             # the animation starts exactly SETTLE_MIN seconds after the game
    ov = None; t0 = time.monotonic(); words_end = 0; finishing = False
    if r.prof["animation"]:
        import gc_anim                       # only constants; cairo is not loaded here
        words = game_boost.words_for(results); lines = game_boost.lines_for(results)
        words_end = max(gc_anim.LAUNCH_DURATION, gc_anim.BURST_T0 + (len(words) + 1) * gc_anim.BURST_DT + 0.8) + 0.5      # never cut the animation short
        try:
            ov = subprocess.Popen(["nice", "-n", "15", sys.executable or "python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "game_overlay.py"), json.dumps({"title": game["name"], "words": words, "lines": lines, "max": int(MAX_WAIT) + 10})],
                                  stdin=subprocess.PIPE, text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception: ov = None
    if ov is None: r.effects_off()
    while True:
        el = time.monotonic() - t0
        if ov is not None:
            if ov.poll() is not None: ov = None; r.effects_off()               # the animation is gone: now the desktop effects can go off
            elif not finishing and el > 1.0 and (el > words_end or el > MAX_WAIT):
                finishing = True
                try: ov.stdin.write("finish\n"); ov.stdin.flush()
                except Exception: pass
        if not r.game_alive() and ov is None: break
        time.sleep(0.25)
    r.finish()
    try: os.remove(mark)
    except Exception: pass
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
