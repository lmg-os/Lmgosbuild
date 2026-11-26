"""LMG OS 2.0: a real lock screen (Super+L, lmg-lock)."""
def migrate(ctx):
    ctx.xfconf_default("xfce4-keyboard-shortcuts", "/commands/custom/<Super>l", "string", "lmg-lock")
