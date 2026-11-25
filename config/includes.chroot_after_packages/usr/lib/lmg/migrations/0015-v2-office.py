"""LMG OS 2.0: Minesword Office in the Start menu's Favorites, and the opener of the common office formats for this user."""
def migrate(ctx):
    ctx.start_menu_favorites(["minesword-office.desktop"])
    try:
        import sys; sys.path.insert(0, "/usr/lib/lmg/office"); import office_core; office_core.register_user()
    except Exception: pass
