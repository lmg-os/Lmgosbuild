"""LMG OS 1.2: a calmer Start menu ( search on top, favorites first, click switches the tab)."""
def migrate(ctx):
    ctx.start_menu_set({"menu-width": "500", "menu-height": "560", "item-icon-size": "2", "category-icon-size": "1",
                        "position-search-alternate": "false", "default-category": "0", "hover-switch-category": "false",
                        "menu-opacity": "96", "recent-items-max": "12", "display-recent": "true"})
