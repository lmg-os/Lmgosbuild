"""LMG OS 2.1: Win+V opens the clipboard history (xfce4-clipman)."""
def migrate(ctx):
    ctx.xfconf_default("xfce4-keyboard-shortcuts", "/commands/custom/<Super>v", "string", "xfce4-popup-clipman")
    # Alt+Tab with previews (LMG Alt+Tab) instead of the plain xfwm4 list
    ctx.xfconf_default("xfce4-keyboard-shortcuts", "/commands/custom/<Alt>Tab", "string", "lmg-alttab")
    ctx.xfconf_default("xfce4-keyboard-shortcuts", "/commands/custom/<Alt><Shift>Tab", "string", "lmg-alttab back")
    ctx.xfconf_default("xfce4-keyboard-shortcuts", "/xfwm4/custom/<Alt>Tab", "string", "void_key")
    ctx.xfconf_default("xfce4-keyboard-shortcuts", "/xfwm4/custom/<Alt><Shift>Tab", "string", "void_key")
    ctx.xfconf_default("xfce4-keyboard-shortcuts", "/commands/custom/<Super>s", "string", "lmg-search")
