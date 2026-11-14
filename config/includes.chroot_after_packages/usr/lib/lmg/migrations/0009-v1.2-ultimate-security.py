"""LMG OS 1.2: Ultimate Security on Alt+F3."""
def migrate(ctx):
    ctx.xfconf_default("xfce4-keyboard-shortcuts", "/commands/custom/<Alt>F3", "string", "lmg-ultimate")
    ctx.xfconf_default("xfce4-keyboard-shortcuts", "/xfwm4/custom/<Alt>F3", "string", "void_key")
