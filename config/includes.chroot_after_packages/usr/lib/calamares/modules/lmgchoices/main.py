#!/usr/bin/env python3
# Calamares job: carry the choices made in the LMG setup pages (light mode, animations, sidebar) into the new system.
# They go into the skeleton of the installed system, so the first user created by the installer starts with them.
import json, os
import libcalamares


def run():
    try:
        with open("/run/lmg/choices.json") as f:
            ch = json.load(f)
    except Exception:
        return None
    root = libcalamares.globalstorage.value("rootMountPoint")
    if not root:
        return None
    d = os.path.join(root, "etc/skel/.config/lmg")
    p = os.path.join(d, "settings.json")
    cur = {}
    try:
        with open(p) as f:
            cur = json.load(f)
    except Exception:
        pass
    cur.update({k: v for k, v in ch.items() if k in ("light_mode", "fancy_animations", "sidebar_pinned")})
    os.makedirs(d, exist_ok=True)
    with open(p, "w") as f:
        json.dump(cur, f, indent=2)
    libcalamares.utils.debug("lmgchoices: wrote " + p)
    return None
