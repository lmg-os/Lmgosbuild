"""FPS / temperature overlay for games (MangoHud). No GTK here: wine_run.py and the Gaming page both use it.
The switches live in ~/.config/lmg/settings.json (gaming_fps, gaming_hud_temp, gaming_hud_usage, gaming_hud_ram)."""
import json, os, shutil

CONF = os.path.expanduser("~/.config/lmg/settings.json")
HUDCONF = os.path.expanduser("~/.config/lmg/mangohud.conf")
DEFAULTS = {"gaming_fps": False, "gaming_hud_temp": True, "gaming_hud_usage": True, "gaming_hud_ram": True}

def settings():
    d = dict(DEFAULTS)
    try:
        with open(CONF) as f: d.update({k: v for k, v in json.load(f).items() if k in DEFAULTS})
    except Exception: pass
    return d

def available(): return bool(shutil.which("mangohud")) or os.path.exists("/usr/lib/mangohud") or os.path.exists("/usr/share/vulkan/implicit_layer.d/MangoHud.json")

def config_text(s):
    lines = ["legacy_layout=false", "position=top-left", "font_size=22", "background_alpha=0.35", "round_corners=8", "fps", "frametime"]
    if s.get("gaming_hud_usage"): lines += ["cpu_stats", "gpu_stats"]
    if s.get("gaming_hud_temp"): lines += ["cpu_temp", "gpu_temp"]
    if s.get("gaming_hud_ram"): lines += ["ram", "vram"]
    return "\n".join(lines) + "\n"

def write_config(s=None):
    s = s or settings()
    try:
        os.makedirs(os.path.dirname(HUDCONF), exist_ok=True)
        text = config_text(s)
        if not os.path.exists(HUDCONF) or open(HUDCONF).read() != text:
            with open(HUDCONF, "w") as f: f.write(text)
    except Exception: pass

def env(force=None):
    """Environment that turns the overlay on for a Windows program (Vulkan layer through DXVK). force: True/False overrides the switch."""
    s = settings(); on = s["gaming_fps"] if force is None else force
    if not on: return {}
    if available():
        write_config(s)
        return {"MANGOHUD": "1", "MANGOHUD_CONFIGFILE": HUDCONF, "MANGOHUD_DLSYM": "1"}
    return {"DXVK_HUD": "fps,gpuload,memory"}          # no MangoHud yet: DXVK's own counter (no temperatures)


# ---------- the overlay for games started from ANYWHERE ----------
# The session starts with MANGOHUD=1 and MANGOHUD_CONFIGFILE=LIVE (etc/X11/Xsession.d/92-lmg-hud): every Vulkan program (all Windows games through DXVK) has
# the overlay ready but hidden ("no_display"). MangoHud watches that file, so lmg-game-watch only has to rewrite it when a game of the list is running.
LIVE = os.path.expanduser("~/.config/lmg/mangohud-live.conf")
HIDDEN = "no_display\n"

def wanted(profile_fps, s=None):
    """Should the overlay show for a game with this profile switch (True / False / None = follow the global switch)?"""
    s = s or settings()
    return bool(s["gaming_fps"]) if profile_fps is None else bool(profile_fps)

def write_live(show, s=None, path=None):
    """Show / hide the overlay in every running game. Written IN PLACE: MangoHud's inotify watch would be lost by a rename. True when the file changed."""
    path = path or LIVE; text = config_text(s or settings()) if show else HIDDEN
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path) and open(path).read() == text: return False
        with open(path, "w") as f: f.write(text)
        return True
    except Exception: return False
