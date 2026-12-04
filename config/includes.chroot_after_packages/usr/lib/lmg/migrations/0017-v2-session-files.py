"""LMG OS 2.0: a user whose home was created by an older version (or whose system was repaired) lacks the files that start the compositor, the sidebar and the first-run steps: give back the missing ones (never replace existing)."""
import os, shutil

def migrate(ctx):
    home = os.path.expanduser("~")
    for sub in ("picom",):
        src = "/etc/skel/.config/" + sub
        if not os.path.isdir(src): continue
        dst = os.path.join(home, ".config", sub); os.makedirs(dst, exist_ok=True)
        for n in os.listdir(src):
            if not os.path.exists(os.path.join(dst, n)):
                shutil.copy2(os.path.join(src, n), os.path.join(dst, n)); ctx.log.append("restored ~/.config/%s/%s" % (sub, n))
