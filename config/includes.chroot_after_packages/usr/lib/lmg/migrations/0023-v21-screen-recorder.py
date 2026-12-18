"""LMG OS 2.1: Win+Shift+R starts/stops the screen recorder."""
def migrate(ctx):
    ctx.xfconf_default("xfce4-keyboard-shortcuts", "/commands/custom/<Super><Shift>r", "string", "lmg-record toggle")
