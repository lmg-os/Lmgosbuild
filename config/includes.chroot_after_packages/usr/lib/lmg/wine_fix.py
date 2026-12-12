"""Why a Windows game failed under Wine, and the fix. Reads the Wine log: a missing DLL is mapped to the winetricks package that brings it,
installed once, and the game is started again. Pure functions (testable) + a small installer that never loops."""
import json, os, re, socket, subprocess

# DLL name pattern -> winetricks verb. First match wins.
DLL_VERBS = [
    (r"^(msvcp|msvcr)140|^vcruntime140|^concrt140|^vcomp140|^ucrtbase|^msvcp_win|^vcruntime140_1", "vcrun2022"),
    (r"^(msvcp|msvcr)120|^vcomp120", "vcrun2013"), (r"^(msvcp|msvcr)110|^vcomp110", "vcrun2012"),
    (r"^(msvcp|msvcr)100|^vcomp100", "vcrun2010"), (r"^(msvcp|msvcr)90|^vcomp90", "vcrun2008"),
    (r"^(msvcp|msvcr)80", "vcrun2005"), (r"^(msvcp|msvcr)71", "vcrun2003"),
    (r"^d3dx9_", "d3dx9"), (r"^d3dx10_", "d3dx10"), (r"^d3dx11_", "d3dx11_43"),
    (r"^d3dcompiler_47", "d3dcompiler_47"), (r"^d3dcompiler_4", "d3dcompiler_43"),
    (r"^xinput", "xinput"), (r"^(xaudio2_|x3daudio|xapofx|xactengine|xact3)", "xact"),
    (r"^mfc140", "mfc140"), (r"^mfc42|^mfc40", "mfc42"), (r"^msxml3", "msxml3"), (r"^msxml6", "msxml6"),
    (r"^gdiplus", "gdiplus"), (r"^quartz", "quartz"), (r"^(physx|nvcuda_physx)", "physx"), (r"^dinput8", "dinput8"),
    (r"^(mscoree|clr|mscorlib|system\.)", "dotnet48"), (r"^(riched|msftedit)", "riched20"),
]
# what to say when the log shows something we cannot fix by installing a package
HINTS = [
    (r"bad EXE format|c0000135", "wine32", "This is a 32-bit program: the 32-bit Windows runtime is needed."),
    (r"Failed to create Vulkan|vkCreateInstance|Vulkan.*not (supported|available)|DXVK:.*(no adapters|Failed)", "novulkan", "The graphics card has no working Vulkan driver, so the game falls back to slower DirectX."),
    (r"err:module:.*vulkan-1", "novulkan", "The Vulkan library is missing or not usable."),
    (r"err:virtual:.*out of memory|Not enough (virtual )?memory", "memory", "The game ran out of memory."),
    (r"copy protection|SecuROM|SafeDisc|Denuvo|EasyAntiCheat|BattlEye", "drm", "This game uses copy protection or an anti-cheat that Wine cannot run."),
]
DEF_ENV = {"WINEESYNC": "1", "PULSE_LATENCY_MSEC": "60", "WINE_LARGE_ADDRESS_AWARE": "1"}     # keeps esync on (the open-files limit is raised), removes audio crackle

def missing_dlls(text):
    out = []
    for m in re.finditer(r"Library ([\w.\-]+\.dll)\s*\(which is needed by|Library ([\w.\-]+\.dll) not found|err:module:import_dll:.*?([\w.\-]+\.dll)", text or "", re.I):
        d = (m.group(1) or m.group(2) or m.group(3)).lower()
        if d not in out: out.append(d)
    return out

def verb_for(dll):
    d = dll.lower()
    for pat, verb in DLL_VERBS:
        if re.search(pat, d): return verb
    return None

def needed_verbs(text):
    vs = []
    for d in missing_dlls(text):
        v = verb_for(d)
        if v and v not in vs: vs.append(v)
    if re.search(r"err:mscoree|Failed to load mono|could not load Mono|wine mono", text or "", re.I) and "dotnet48" not in vs: vs.append("dotnet48")
    return vs

def hints(text):
    seen, out = set(), []
    for pat, key, msg in HINTS:
        if key not in seen and re.search(pat, text or "", re.I): seen.add(key); out.append((key, msg))
    return out

def online(timeout=3):
    try: socket.create_connection(("1.1.1.1", 443), timeout=timeout).close(); return True
    except Exception: return False

def _state(prefix):
    try: return json.load(open(prefix + "/.lmg-verbs.json"))
    except Exception: return {}

def _save(prefix, st):
    try: json.dump(st, open(prefix + "/.lmg-verbs.json", "w"))
    except Exception: pass

def install_verbs(prefix, verbs, run, note, which=None):
    """Install each verb at most 3 times in the life of this Wine folder (a missing network must not make every start slow). Returns the verbs installed now."""
    import shutil
    which = which or shutil.which
    if not verbs or not which("winetricks"): return []
    st = _state(prefix); todo = [v for v in verbs if st.get(v) != "ok" and int(st.get(v + ".try", 0)) < 3]
    if not todo or not online(): return []
    done = []
    for v in todo:
        note("Installing the Windows component %s for this program (needs internet, one time)..." % v)
        ok = run(["winetricks", "-q", v], timeout=1500) == 0
        st[v] = "ok" if ok else st.get(v); st[v + ".try"] = int(st.get(v + ".try", 0)) + 1; _save(prefix, st)
        if ok: done.append(v)
    return done

BASE = ["corefonts", "vcrun2022", "d3dcompiler_47"]
def ensure_base(prefix, run, note):
    """The components almost every game expects, once per Wine folder, when the internet is there (skipped silently when it is not)."""
    return install_verbs(prefix, BASE, run, note)

# ---------- dark colours for Windows dialogs (the "Open file" list of Wine is white otherwise) ----------
DARK = {"Window": "10 18 34", "WindowText": "230 239 255", "ButtonFace": "21 33 60", "ButtonText": "230 239 255", "ButtonHilight": "40 60 100",
        "ButtonShadow": "8 14 28", "Menu": "16 26 48", "MenuText": "230 239 255", "GrayText": "138 157 192", "InfoWindow": "16 26 48", "InfoText": "230 239 255",
        "Hilight": "20 89 199", "HilightText": "255 255 255", "AppWorkSpace": "6 10 20"}

def set_colors(reg_text, colors):
    """user.reg text -> same text with [Control Panel\\\\Colors] set to `colors` (section created when missing)."""
    head = "[Control Panel\\\\Colors]"; lines = (reg_text or "").split("\n"); out = []; i = 0; done = False
    while i < len(lines):
        ln = lines[i]
        if ln.startswith(head):
            out.append(ln); i += 1
            if i < len(lines) and lines[i].startswith("#time="): out.append(lines[i]); i += 1
            keep = []
            while i < len(lines) and lines[i].strip() != "":
                m = re.match(r'"([^"]+)"=', lines[i])
                if not (m and m.group(1) in colors): keep.append(lines[i])
                i += 1
            out += ['"%s"="%s"' % (k, v) for k, v in colors.items()] + keep; done = True; continue
        out.append(ln); i += 1
    if not done:
        out += ["", head, "#time=1d0000000000000"] + ['"%s"="%s"' % (k, v) for k, v in colors.items()] + [""]
    return "\n".join(out)

def apply_dark(prefix, colors=None):
    """Once per Wine folder, and only while no wineserver is running (it would write its own copy back over ours)."""
    mark = prefix + "/.lmg-dark"; reg = prefix + "/user.reg"
    if os.path.exists(mark) or not os.path.exists(reg): return False
    if subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "wineserver"], capture_output=True).returncode == 0: return False
    try:
        t = open(reg, errors="replace").read(); open(reg, "w").write(set_colors(t, colors or DARK)); open(mark, "w").write("ok\n"); return True
    except Exception: return False
