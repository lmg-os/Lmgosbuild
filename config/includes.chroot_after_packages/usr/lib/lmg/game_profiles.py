"""LMG Game Engine, part 2: what should this game get? Combines the computer's tier (game_hw), the game's graphics API (read from the .exe),
the profile list and the user's own file into one plan: environment variables, whether to use a lower-resolution + upscaling window (gamescope),
whether to switch off the compositor and background work while playing. Pure functions; wine_run.py applies the plan."""
import json, os, re, shutil

PROFILES = "/usr/share/lmg/games/profiles.json"
USERDIR = os.path.expanduser("~/.config/lmg/games")
CACHE = os.path.expanduser("~/.cache/lmg/game")

def load_profiles(path=PROFILES):
    try:
        with open(path) as f: return json.load(f)
    except Exception: return {"tiers": {}, "games": {}}

def detect_api(data):
    """Highest Direct3D (or OpenGL/Vulkan) the program asks for, from the DLL names inside the .exe. data: bytes (first few MB)."""
    low = data.lower()
    for dll, api in ((b"d3d12.dll", "d3d12"), (b"vulkan-1.dll", "vulkan"), (b"d3d11.dll", "d3d11"), (b"d3d10", "d3d11"), (b"d3d9.dll", "d3d9"),
                     (b"d3d8.dll", "d3d8"), (b"ddraw.dll", "ddraw"), (b"opengl32.dll", "opengl")):
        if dll in low: return api
    return "unknown"

def is_large_address_aware(data):
    """PE header flag IMAGE_FILE_LARGE_ADDRESS_AWARE (0x20): a 32-bit game that can use more than 2 GB."""
    try:
        pe = int.from_bytes(data[0x3c:0x40], "little")
        return bool(int.from_bytes(data[pe + 22:pe + 24], "little") & 0x20)
    except Exception: return False

def merge(a, b):
    """b over a. env dicts merge key by key; DXVK_CONFIG pieces are joined instead of replaced."""
    out = dict(a)
    for k, v in b.items():
        if k == "env":
            e = dict(a.get("env", {}))
            for ek, ev in v.items():
                if ek == "DXVK_CONFIG" and e.get(ek): e[ek] = e[ek].rstrip("; ") + ";" + ev
                else: e[ek] = ev
            out["env"] = e
        else: out[k] = v
    return out

def read_user(exe, userdir=None):
    try:
        with open(os.path.join(userdir or USERDIR, exe + ".json")) as f: return json.load(f)
    except Exception: return {}

def base_env(hw, cache=None):
    cache = cache or CACHE
    cores = hw.get("cpu", {}).get("threads", 2)
    e = {
        "WINEESYNC": "1", "WINEFSYNC": "1",                       # Wine's fast thread synchronisation (needs no special kernel with Debian 13)
        "WINE_LARGE_ADDRESS_AWARE": "1",
        "DXVK_STATE_CACHE_PATH": cache + "/dxvk", "DXVK_LOG_LEVEL": "none",
        "VKD3D_SHADER_CACHE_PATH": cache + "/vkd3d", "VKD3D_DEBUG": "none",
        "MESA_SHADER_CACHE_DIR": cache + "/mesa", "MESA_SHADER_CACHE_MAX_SIZE": "2G",
        "__GL_SHADER_DISK_CACHE": "1", "__GL_SHADER_DISK_CACHE_PATH": cache + "/nv", "__GL_SHADER_DISK_CACHE_SKIP_CLEANUP": "1",
        "__GL_THREADED_OPTIMIZATIONS": "1", "mesa_glthread": "true",
        "DXVK_CONFIG": "dxvk.numCompilerThreads = %d" % max(1, min(cores, 8)),
    }
    g = hw.get("gpu", {}).get("vendor")
    if g == "intel":
        e["ANV_ENABLE_PIPELINE_CACHE"] = "1"
    if g == "amd":
        e["RADV_PERFTEST"] = "gpl"; e["AMD_VULKAN_ICD"] = "RADV"
    if g == "nvidia":
        e["__GL_YIELD"] = "NOTHING"
    return e

def plan(exe_path, hw, data=b"", profiles=None, userdir=None, cache=None, screen=None, have_gamescope=False):
    """The whole decision as a dict: env, api, scale, gamescope args, suspend_compositor, background, cpu_boost, gpu_boost, name, laa."""
    P = profiles if profiles is not None else load_profiles()
    exe = os.path.basename(exe_path).lower()
    cfg = merge({}, P.get("tiers", {}).get(hw.get("tier", "mid"), {}))
    game = P.get("games", {}).get(exe, {})
    api = game.get("api") or detect_api(data)
    cfg = merge(cfg, {k: v for k, v in game.items() if k not in ("name", "api")})
    cfg = merge(cfg, read_user(exe, userdir))
    env = merge({"env": base_env(hw, cache)}, {"env": cfg.get("env", {})})["env"]
    if api in ("d3d8", "d3d9", "d3d11", "d3d12") and hw.get("tier") == "ultralow" and hw.get("ram_mb", 0) < 5000:
        env["DXVK_CONFIG"] += ";dxgi.maxSharedMemory = 1024"       # tell the game there is less memory so it picks lighter textures
    scale = float(cfg.get("scale", 1.0))
    gs = []
    if have_gamescope and scale < 1.0 and screen and api != "unknown":
        w, h = screen
        gs = ["gamescope", "-W", str(w), "-H", str(h), "-w", str(int(w * scale) // 2 * 2), "-h", str(int(h * scale) // 2 * 2), "-F", "fsr", "-f", "--"]
    return {"exe": exe, "name": game.get("name", os.path.basename(exe_path)), "api": api, "laa": bool(game.get("laa")) or is_large_address_aware(data),
            "env": env, "gamescope": gs, "scale": scale, "suspend_compositor": bool(cfg.get("suspend_compositor")),
            "background": cfg.get("background", "none"), "cpu_boost": bool(cfg.get("cpu_boost")), "gpu_boost": bool(cfg.get("gpu_boost")),
            "tier": hw.get("tier")}

def head_bytes(path, n=6 * 1024 * 1024):
    try:
        with open(path, "rb") as f: return f.read(n)
    except OSError: return b""
