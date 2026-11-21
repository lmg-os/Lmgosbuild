"""LMG OS 2: LMG Customize in the Start menu, and the tiling shortcuts (Super+T toggles tiling, Super+arrows focus, Super+Shift+arrows swap, Super+F float)."""
def migrate(ctx):
    ch = "xfce4-keyboard-shortcuts"
    for key, cmd in (("<Super>t", "lmg-tile toggle"), ("<Super>f", "lmg-tile float"),
                     ("<Super>Left", "lmg-tile focus L"), ("<Super>Right", "lmg-tile focus R"), ("<Super>Up", "lmg-tile focus U"), ("<Super>Down", "lmg-tile focus D"),
                     ("<Super><Shift>Left", "lmg-tile swap L"), ("<Super><Shift>Right", "lmg-tile swap R"), ("<Super><Shift>Up", "lmg-tile swap U"), ("<Super><Shift>Down", "lmg-tile swap D"),
                     ("<Super><Primary>Left", "lmg-tile resize L"), ("<Super><Primary>Right", "lmg-tile resize R"), ("<Super><Primary>Up", "lmg-tile resize U"), ("<Super><Primary>Down", "lmg-tile resize D")):
        ctx.xfconf_default(ch, "/commands/custom/" + key, "string", cmd)
    ctx.start_menu_favorites(["lmg-customize.desktop"])
