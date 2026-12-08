"""LMG OS 2.0: the computer asks for the password after sleep / hibernate. (Older versions switched this OFF, so it is set on purpose.)"""
import subprocess

def migrate(ctx):
    for ch, prop, t, v in (("xfce4-power-manager", "/xfce4-power-manager/lock-screen-suspend-hibernate", "bool", "true"),
                           ("xfce4-session", "/general/LockCommand", "string", "lmg-lock")):
        r = subprocess.run(["xfconf-query", "-c", ch, "-p", prop, "-n", "-t", t, "-s", v], capture_output=True, text=True)
        ctx.log.append("%s %s=%s (%s)" % (ch, prop, v, "ok" if r.returncode == 0 else "failed"))
