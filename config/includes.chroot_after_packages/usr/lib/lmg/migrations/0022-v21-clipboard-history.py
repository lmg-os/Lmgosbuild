"""LMG OS 2.1: Win+V opens the clipboard history (xfce4-clipman)."""
def migrate(ctx):
    ctx.xfconf_default("xfce4-keyboard-shortcuts", "/commands/custom/<Super>v", "string", "xfce4-popup-clipman")
