"""LMG Game Center library (no GTK): the user's games, detection of installed ones, per-game profiles, how to start a game, and the games catalogue.
Saved in ~/.config/lmg/games.json."""
import configparser, glob, hashlib, json, os, re, shutil

STORE = os.path.expanduser("~/.config/lmg/games.json")
DEFAULT_PROFILE = {"boost": True, "animation": True, "fps": None, "gamemode": True, "args": "", "env": ""}   # fps: None = follow the global switch
SKIP_STEAM = re.compile(r"proton|steam linux runtime|steamworks|redistributable|sdk|dedicated server", re.I)
SKIP_EXE = re.compile(r"unins|setup|install|redist|vcredist|dxsetup|crash|updater|helper|config|dotnet|vc_redist", re.I)

def _gid(kind, target): return kind[0] + hashlib.sha1(("%s:%s" % (kind, target)).encode()).hexdigest()[:10]

def load(path=None):
    try:
        d = json.load(open(path or STORE))
        if isinstance(d, dict) and isinstance(d.get("games"), list): return d
    except Exception: pass
    return {"games": []}

def save(d, path=None):
    path = path or STORE
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"; json.dump(d, open(tmp, "w"), indent=1, ensure_ascii=False); os.replace(tmp, path); return True
    except Exception: return False

def profile(game):
    p = dict(DEFAULT_PROFILE); p.update({k: v for k, v in (game.get("profile") or {}).items() if k in DEFAULT_PROFILE}); return p

def make_game(kind, name, target, appid=None, how="manual"):
    return {"id": _gid(kind, appid or target), "name": name, "kind": kind, "target": target, "appid": appid, "how": how, "profile": {}}

def add(d, game):
    """Adds unless the same id is already there. Returns True if added."""
    if any(g["id"] == game["id"] for g in d["games"]): return False
    d["games"].append(game); return True

def kind_of_path(path):
    low = path.lower()
    if low.endswith((".exe", ".bat", ".lnk")): return "exe"
    if low.endswith(".desktop"): return "desktop"
    return "native"

def name_from_path(path):
    n = os.path.splitext(os.path.basename(path))[0]
    return re.sub(r"[_\-]+", " ", n).strip().title() or n

# ---------- detection ----------
def steam_roots(home=None):
    home = home or os.path.expanduser("~"); roots = []
    for b in (".steam/steam", ".local/share/Steam", ".var/app/com.valvesoftware.Steam/.local/share/Steam"):
        p = os.path.join(home, b, "steamapps")
        if os.path.isdir(p) and p not in roots: roots.append(p)
    for r in list(roots):
        try: txt = open(os.path.join(r, "libraryfolders.vdf"), errors="ignore").read()
        except OSError: continue
        for m in re.finditer(r'"path"\s+"([^"]+)"', txt):
            p = os.path.join(m.group(1), "steamapps")
            if os.path.isdir(p) and p not in roots: roots.append(p)
    return roots

def detect_steam(home=None):
    out = []
    for r in steam_roots(home):
        for f in glob.glob(os.path.join(r, "appmanifest_*.acf")):
            try: txt = open(f, errors="ignore").read()
            except OSError: continue
            a = re.search(r'"appid"\s+"(\d+)"', txt); n = re.search(r'"name"\s+"([^"]+)"', txt)
            if a and n and not SKIP_STEAM.search(n.group(1)): out.append(make_game("steam", n.group(1), "steam://rungameid/" + a.group(1), a.group(1), "auto"))
    return out

def detect_desktop(dirs=None):
    out = []
    dirs = dirs or ["/usr/share/applications", os.path.expanduser("~/.local/share/applications")]
    for d in dirs:
        for f in sorted(glob.glob(os.path.join(d, "*.desktop"))):
            cp = configparser.RawConfigParser(strict=False, interpolation=None)
            try: cp.read(f, encoding="utf-8")
            except Exception: continue
            if not cp.has_section("Desktop Entry"): continue
            e = cp["Desktop Entry"]
            if e.get("NoDisplay", "false").lower() == "true" or e.get("Type", "Application") != "Application": continue
            cats = [c for c in e.get("Categories", "").split(";") if c]
            if "Game" in cats and "Settings" not in cats and "lmg" not in os.path.basename(f) and "LMG" not in e.get("Name", ""):
                out.append(make_game("desktop", e.get("Name", os.path.basename(f)[:-8]), os.path.basename(f)[:-8], None, "auto"))
    return out

def detect_exes(dirs=None, depth=3):
    out = []
    for base in dirs or [os.path.expanduser("~/Games")]:
        if not os.path.isdir(base): continue
        b0 = base.rstrip("/").count("/")
        for dp, dn, fn in os.walk(base):
            if dp.count("/") - b0 >= depth: dn[:] = []
            for f in fn:
                if f.lower().endswith(".exe") and not SKIP_EXE.search(f):
                    p = os.path.join(dp, f); out.append(make_game("exe", name_from_path(p) if dp == base else os.path.basename(dp), p, None, "auto"))
    seen, res = set(), []                       # one entry per game folder
    for g in out:
        k = os.path.dirname(g["target"])
        if k not in seen: seen.add(k); res.append(g)
    return res

def detect_all(home=None, desktop_dirs=None, exe_dirs=None):
    return detect_steam(home) + detect_desktop(desktop_dirs) + detect_exes(exe_dirs)

def sync(d, found):
    """Adds new finds; returns how many were new. Games the user removed stay removed (kept in d['hidden'])."""
    hidden = set(d.get("hidden", [])); n = 0
    for g in found:
        if g["id"] in hidden: continue
        if add(d, g): n += 1
    return n

def remove(d, gid):
    g = next((x for x in d["games"] if x["id"] == gid), None)
    if not g: return False
    d["games"].remove(g)
    if g.get("how") == "auto": d.setdefault("hidden", []).append(gid)
    return True

# ---------- starting ----------
def launch_command(game, hud_env=None, have=None):
    """(argv, extra_env). have: set of available tools (default: looked up). The boost itself is done by the launcher, not here."""
    have = have if have is not None else {t for t in ("gamemoderun", "mangohud", "gtk-launch", "steam") if shutil.which(t)}
    p = profile(game); env = {"LMG_BOOST_DONE": "1"}; k = game["kind"]
    for part in re.split(r"\s+", p["env"].strip()) if p["env"].strip() else []:
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=\S*", part): env[part.split("=", 1)[0]] = part.split("=", 1)[1]
    if hud_env: env.update(hud_env)
    extra = [a for a in re.split(r"\s+", p["args"].strip()) if a] if p["args"].strip() else []
    if k == "steam":
        argv = ["steam", game["target"]] if "steam" in have else ["xdg-open", game["target"]]
    elif k == "desktop":
        argv = ["gtk-launch", game["target"]] if "gtk-launch" in have else ["gio", "launch", game["target"]]
    elif k == "exe":
        argv = ["lmg-wine-run", game["target"]]; env["LMG_FPS"] = "1" if p["fps"] else "0" if p["fps"] is False else env.get("LMG_FPS", "")
        if not env["LMG_FPS"]: del env["LMG_FPS"]
    else:
        argv = [game["target"]] + extra
        if p["fps"] and "mangohud" in have: argv = ["mangohud"] + argv
        if p["gamemode"] and "gamemoderun" in have: argv = ["gamemoderun"] + argv
    return argv, env

def steam_pid(appid, proc="/proc"):
    """PID of a running Steam game: Steam sets SteamAppId (or passes AppId=N) to the game's process."""
    want = str(appid)
    for d in os.listdir(proc):
        if not d.isdigit(): continue
        try:
            env = open(os.path.join(proc, d, "environ"), "rb").read().split(b"\0")
            if b"SteamAppId=" + want.encode() in env: return int(d)
            cmd = open(os.path.join(proc, d, "cmdline"), "rb").read().split(b"\0")
            if b"AppId=" + want.encode() in cmd and b"reaper" not in cmd[0]: return int(d)
        except OSError: continue
    return None

# ---------- the games catalogue ----------
CATALOG = [  # (name, genre, steam appid or 0)
 ("Counter-Strike 2", "Shooter", 730), ("Dota 2", "MOBA", 570), ("Team Fortress 2", "Shooter", 440), ("Apex Legends", "Battle royale", 1172470), ("PUBG: Battlegrounds", "Battle royale", 578080),
 ("Grand Theft Auto V", "Action", 271590), ("Red Dead Redemption 2", "Action", 1174180), ("Rust", "Survival", 252490), ("Terraria", "Sandbox", 105600), ("Stardew Valley", "Farming", 413150),
 ("Elden Ring", "RPG", 1245620), ("Cyberpunk 2077", "RPG", 1091500), ("The Witcher 3: Wild Hunt", "RPG", 292030), ("Skyrim Special Edition", "RPG", 489830), ("Fallout 4", "RPG", 377160),
 ("Portal 2", "Puzzle", 620), ("Left 4 Dead 2", "Shooter", 550), ("Rocket League", "Sports", 252950), ("Among Us", "Party", 945360), ("Fall Guys", "Party", 1097150),
 ("Hades", "Roguelike", 1145360), ("Hollow Knight", "Metroidvania", 367520), ("Baldur's Gate 3", "RPG", 1086940), ("Valheim", "Survival", 892970), ("Palworld", "Survival", 1623730),
 ("Helldivers 2", "Shooter", 553850), ("Cities: Skylines", "Simulation", 255710), ("Euro Truck Simulator 2", "Simulation", 227300), ("Garry's Mod", "Sandbox", 4000), ("Don't Starve Together", "Survival", 322330),
 ("Subnautica", "Survival", 264710), ("Satisfactory", "Factory", 526870), ("Factorio", "Factory", 427520), ("Dead by Daylight", "Horror", 381210), ("Rainbow Six Siege", "Shooter", 359550),
 ("Warframe", "Action", 230410), ("Path of Exile", "ARPG", 238960), ("Lethal Company", "Horror", 1966720), ("Phasmophobia", "Horror", 739630), ("Counter-Strike 1.6", "Shooter", 10),
 ("Half-Life 2", "Shooter", 220), ("Portal", "Puzzle", 400), ("Brawlhalla", "Fighting", 291550), ("Destiny 2", "Shooter", 1085660), ("Monster Hunter: World", "Action", 582010),
 ("Dark Souls III", "RPG", 374320), ("Sekiro: Shadows Die Twice", "Action", 814380), ("DOOM Eternal", "Shooter", 782330), ("Resident Evil 4", "Horror", 2050650), ("Hogwarts Legacy", "RPG", 990080),
 ("Starfield", "RPG", 1716740), ("No Man's Sky", "Exploration", 275850), ("Slay the Spire", "Card", 646570), ("Celeste", "Platformer", 504230), ("Undertale", "RPG", 391540),
 ("Cuphead", "Platformer", 268910), ("Vampire Survivors", "Roguelike", 1794680), ("Hearts of Iron IV", "Strategy", 394360), ("Sid Meier's Civilization VI", "Strategy", 289070), ("Age of Empires II: DE", "Strategy", 813780),
 ("Minecraft (Java)", "Sandbox", 0), ("Roblox", "Sandbox", 0), ("League of Legends", "MOBA", 0), ("Valorant", "Shooter", 0), ("Genshin Impact", "RPG", 0), ("Fortnite", "Battle royale", 0),
 ("Osu!", "Rhythm", 0), ("SuperTuxKart", "Racing", 0), ("0 A.D.", "Strategy", 0), ("Mindustry", "Strategy", 0), ("OpenTTD", "Simulation", 0), ("Xonotic", "Shooter", 0), ("Veloren", "Sandbox", 0),
]
STEAM_STORE = "https://store.steampowered.com/app/%d"
FREE_LINUX = {"SuperTuxKart": "supertuxkart", "0 A.D.": "0ad", "Mindustry": "mindustry", "OpenTTD": "openttd", "Xonotic": "xonotic"}  # in Debian: apt package

def catalog(installed_names=()):
    have = {re.sub(r"\W+", "", n).lower() for n in installed_names}
    return [{"name": n, "genre": g, "appid": a, "installed": re.sub(r"\W+", "", n).lower() in have, "apt": FREE_LINUX.get(n)} for n, g, a in CATALOG]
