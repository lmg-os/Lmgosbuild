"""LMG OS 1.2: the Task Manager is its own app now; Ctrl+Shift+Esc opens it (a shortcut the user set differently is kept)."""
def migrate(ctx):
    ch = "xfce4-keyboard-shortcuts"; p = "/commands/custom/<Primary><Shift>Escape"
    import subprocess
    cur = subprocess.run(["xfconf-query", "-c", ch, "-p", p], capture_output=True, text=True)
    if cur.returncode == 0 and cur.stdout.strip() == "lmg-control-panel taskmgr":          # our old value: update it
        subprocess.run(["xfconf-query", "-c", ch, "-p", p, "-s", "lmg-taskmgr"], capture_output=True); ctx.log.append("taskmgr shortcut updated")
    else: ctx.xfconf_default(ch, p, "string", "lmg-taskmgr")
