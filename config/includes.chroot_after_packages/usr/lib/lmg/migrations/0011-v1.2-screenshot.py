"""LMG OS 1.2: LMG Screenshot on PrtSc (Alt+PrtSc window, Shift+PrtSc area, Win+Shift+S area)."""
def migrate(ctx):
    ch = "xfce4-keyboard-shortcuts"
    ctx.xfconf_default(ch, "/commands/custom/Print", "string", "lmg-shot")
    ctx.xfconf_default(ch, "/commands/custom/<Alt>Print", "string", "lmg-shot --window")
    ctx.xfconf_default(ch, "/commands/custom/<Shift>Print", "string", "lmg-shot --region")
    ctx.xfconf_default(ch, "/commands/custom/<Super><Shift>s", "string", "lmg-shot --region")
