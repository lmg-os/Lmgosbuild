"""LMG design kit: one look for every LMG app (Settings, Control Panel, Customize, Minesword Services, Game Center).
Pieces: coloured icon badges, a branded sidebar with groups + search + footer, a page banner (icon, title, subtitle, chips),
section headers inside cards, stat tiles. Styling lives in LMG-Neon gtk.css (classes lmg-*, ib-*)."""
import os
from lmgcommon import *
from gi.repository import GdkPixbuf

COLORS = ("blue", "cyan", "teal", "green", "amber", "orange", "pink", "purple", "red", "indigo")


def glyph_image(name, size, scale=None):
    """Our own line glyph ("@key") or a theme icon name -> Gtk.Image (sharp on high-DPI screens)."""
    if name and name.startswith("@"):
        import ui_glyphs
        sc = scale or (Gdk.Screen.get_default().get_monitor_scale_factor(0) if Gdk.Screen.get_default() else 1) or 1
        pb = ui_glyphs.pixbuf(name[1:], int(size * sc))
        if pb is not None:
            try:
                surf = Gdk.cairo_surface_create_from_pixbuf(pb, int(sc), None); return Gtk.Image.new_from_surface(surf)
            except Exception:                                     # no pycairo bridge: plain pixbuf, scaled to the wanted size
                return Gtk.Image.new_from_pixbuf(pb.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR) if sc != 1 else pb)
        name = "applications-system-symbolic"
    img = Gtk.Image.new_from_icon_name(name or "applications-system-symbolic", Gtk.IconSize.BUTTON); img.set_pixel_size(size); return img


def gl(key, icon):
    import ui_glyphs
    return "@" + key if key in ui_glyphs.GLYPHS else icon


def badge(icon, color="blue", size=16, big=False):
    """A rounded gradient tile with a white symbolic icon (like the app icons of a phone settings screen)."""
    box = Gtk.Box(); box.set_valign(Gtk.Align.CENTER); box.set_halign(Gtk.Align.CENTER)
    ctx = box.get_style_context(); ctx.add_class("lmg-ib"); ctx.add_class("ib-" + color)
    if big: ctx.add_class("ib-big")
    img = glyph_image(icon, size + (12 if big else 0)); box.pack_start(img, True, True, 0)
    return box


def chip(text, kind=""):
    l = Gtk.Label(label=text); c = l.get_style_context(); c.add_class("lmg-pill")
    if kind: c.add_class("pill-" + kind)
    l.set_valign(Gtk.Align.CENTER); return l


class NavList(Gtk.ScrolledWindow):
    """Scrollable sidebar list: group captions + items made of a coloured badge and a label; the active one has an accent bar."""
    def __init__(self, on_select):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.AUTOMATIC)
        self.on_select = on_select; self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.box.set_margin_bottom(10); self.add(self.box)
        self.items = {}; self.group_of = {}; self.groups = {}; self.words = {}; self.cur_group = None; self.hidden = set()

    def group(self, text):
        l = Gtk.Label(label=text.upper() if text.isascii() else text, xalign=0); l.get_style_context().add_class("lmg-group")
        self.box.pack_start(l, False, False, 0); self.groups[l] = []; self.cur_group = l

    def item(self, key, icon, label, color="blue", words=""):
        b = Gtk.Button(); b.set_relief(Gtk.ReliefStyle.NONE); b.get_style_context().add_class("lmg-nav")
        h = Gtk.Box(spacing=11); h.pack_start(badge(gl(key, icon), color), False, False, 0)
        lab = Gtk.Label(label=label, xalign=0); lab.set_ellipsize(3); h.pack_start(lab, True, True, 0); b.add(h)
        b.connect("clicked", lambda _b, k=key: self.on_select(k))
        self.box.pack_start(b, False, False, 0); self.items[key] = b; self.words[key] = (label + " " + words).lower()
        if self.cur_group is not None: self.groups[self.cur_group].append(key); self.group_of[key] = self.cur_group
        return b

    def active(self, key):
        for k, b in self.items.items():
            (b.get_style_context().add_class if k == key else b.get_style_context().remove_class)("active")

    def set_hidden(self, key, hide):
        (self.hidden.add if hide else self.hidden.discard)(key); self.filter(getattr(self, "_q", ""))

    def filter(self, q):
        """Hide items that do not match the search text (and group captions with nothing left); returns the first match."""
        self._q = q = (q or "").strip().lower(); first = None
        for k, b in self.items.items():
            hit = k not in self.hidden and ((not q) or all(w in self.words[k] for w in q.split()))
            b.set_visible(hit)
            if hit and first is None: first = k
        for g, keys in self.groups.items():
            g.set_visible(any(self.items[k].get_visible() for k in keys))
        return first


def sidebar(title, subtitle=None, nav=None, search_cb=None, footer=None, logo=True, icon_name=None):
    """The whole left column: brand block (logo, name, version chip), optional search, the NavList, a footer line."""
    side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); side.get_style_context().add_class("lmg-side")
    br = Gtk.Box(spacing=12); br.get_style_context().add_class("lmg-brand")
    img = None
    if icon_name:
        img = Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.DIALOG); img.set_pixel_size(40)
    elif logo:
        try: img = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(SHARE + "/branding/logo-main.png", 40, 40))
        except Exception: img = None
    if img is not None: br.pack_start(img, False, False, 0)
    tv = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1); tv.set_valign(Gtk.Align.CENTER)
    tl = Gtk.Label(label=title, xalign=0); tl.get_style_context().add_class("lmg-title"); tl.set_ellipsize(3); tv.pack_start(tl, False, False, 0)
    if subtitle:
        st = Gtk.Label(label=subtitle, xalign=0); st.get_style_context().add_class("lmg-brand-sub"); tv.pack_start(st, False, False, 0)
    br.pack_start(tv, True, True, 0); side.pack_start(br, False, False, 0)
    ent = None
    if search_cb:
        ent = Gtk.SearchEntry(); ent.get_style_context().add_class("lmg-search"); ent.set_margin_start(12); ent.set_margin_end(12); ent.set_margin_bottom(8)
        ent.connect("search-changed", search_cb); side.pack_start(ent, False, False, 0)
    if nav is not None: side.pack_start(nav, True, True, 0)
    if footer:
        f = Gtk.Label(label=footer, xalign=0); f.get_style_context().add_class("lmg-sidefoot"); f.set_justify(Gtk.Justification.LEFT)
        side.pack_start(f, False, False, 0)
    return side, ent


def banner(icon, color, title, sub=None, chips=()):
    """Page banner: big badge + title + subtitle (+ status chips on the right), on a soft tinted panel with a faint large icon behind."""
    ov = Gtk.Overlay(); ov.get_style_context().add_class("lmg-banner-wrap")
    row = Gtk.Box(spacing=16); ctx = row.get_style_context(); ctx.add_class("lmg-banner"); ctx.add_class("bn-" + color)
    row.pack_start(badge(icon, color, 22, big=True), False, False, 0)
    col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3); col.set_valign(Gtk.Align.CENTER)
    h = Gtk.Label(label=title, xalign=0, wrap=True); h.get_style_context().add_class("lmg-h1"); col.pack_start(h, False, False, 0)
    if sub:
        s = Gtk.Label(label=sub, xalign=0, wrap=True); s.get_style_context().add_class("lmg-sub"); col.pack_start(s, False, False, 0)
    row.pack_start(col, True, True, 0)
    for c in chips: row.pack_end(c, False, False, 0)
    ov.add(row)
    ghost = glyph_image(icon, 92); ghost.set_opacity(0.08)
    ghost.get_style_context().add_class("lmg-ghost"); ghost.set_halign(Gtk.Align.END); ghost.set_valign(Gtk.Align.CENTER); ghost.set_margin_end(18)
    ov.add_overlay(ghost); ov.set_overlay_pass_through(ghost, True)
    return ov


def decorate(box, icon, color, title=None, sub=None, chips=()):
    """Turns the first heading of a page (lmg-head box made by lmgcommon.heading) into a banner. A page without a heading gets one from title/sub."""
    kids = box.get_children(); head = kids[0] if kids else None
    t_, s_ = title, sub
    if head is not None and head.get_style_context().has_class("lmg-head"):
        labs = head.get_children()
        t_ = labs[0].get_text() if labs else title
        s_ = labs[1].get_text() if len(labs) > 1 else sub
        box.remove(head)
    elif head is not None and getattr(head, "_lmg_banner", False):
        return
    if not t_: return
    for kid in box.get_children():              # the first card often repeats the banner title: drop that repeated title
        try:
            first = kid.get_children()[0]
            if isinstance(first, Gtk.Label) and first.get_text().strip().lower() == (t_ or "").strip().lower(): first.set_no_show_all(True); first.hide()
            elif isinstance(first, Gtk.Box) and first.get_children() and isinstance(first.get_children()[0], Gtk.Label) and first.get_children()[0].get_text().strip().lower() == (t_ or "").strip().lower():
                first.get_children()[0].set_no_show_all(True); first.get_children()[0].hide()
        except Exception: pass
        break
    bn = banner(icon, color, t_, s_, chips); bn._lmg_banner = True
    box.pack_start(bn, False, False, 0); box.reorder_child(bn, 0); bn.show_all()


def section(title, icon="applications-system-symbolic", color="blue", sub=None):
    """Header row for a block inside a page: small badge, bold title, hairline."""
    b = Gtk.Box(spacing=10); b.get_style_context().add_class("lmg-sec")
    b.pack_start(badge(icon, color, 13), False, False, 0)
    v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    l = Gtk.Label(label=title, xalign=0); l.get_style_context().add_class("lmg-sec-t"); v.pack_start(l, False, False, 0)
    if sub:
        s = Gtk.Label(label=sub, xalign=0, wrap=True); s.get_style_context().add_class("lmg-sub"); v.pack_start(s, False, False, 0)
    b.pack_start(v, True, True, 0); return b


def stat(value, caption, color="blue"):
    """Small tile: big number + caption, tinted by colour."""
    v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); c = v.get_style_context(); c.add_class("lmg-stattile"); c.add_class("bn-" + color)
    a = Gtk.Label(label=str(value), xalign=0); a.get_style_context().add_class("lmg-stat"); v.pack_start(a, False, False, 0)
    b = Gtk.Label(label=caption, xalign=0); b.get_style_context().add_class("lmg-sub"); v.pack_start(b, False, False, 0)
    return v


def content_area(stack):
    stack.get_style_context().add_class("lmg-content"); return stack
