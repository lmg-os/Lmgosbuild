"""LMG OS 2.1: the Tutorial app is gone. Hide its leftovers for this user (an upgrade cannot delete the old system files)."""
import os

def migrate(ctx):
    home = os.path.expanduser("~")
    for p in ("Desktop/LMG-OS-Tutorial.desktop", ".config/autostart/lmg-first-run.desktop"):
        f = os.path.join(home, p)
        if os.path.exists(f):
            try: os.remove(f); ctx.log.append("removed " + p)
            except OSError as e: ctx.log.append("could not remove %s: %s" % (p, e))
    d = os.path.join(home, ".local", "share", "applications")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "lmg-tutorial.desktop"), "w") as fh:
        fh.write("[Desktop Entry]\nType=Application\nName=LMG OS Tutorial\nHidden=true\n")
    rc = os.path.join(os.environ.get("LMG_USER_CONF", os.path.join(home, ".config")), "xfce4", "panel", "whiskermenu-1.rc")
    try:
        lines = open(rc).read().split("\n")
        out = []
        for l in lines:
            if l.startswith("favorites=") or l.startswith("recent="):
                k, v = l.split("=", 1)
                l = k + "=" + ",".join(x for x in v.split(",") if x != "lmg-tutorial.desktop")
            out.append(l)
        open(rc, "w").write("\n".join(out))
    except OSError:
        pass
