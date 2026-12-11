#!/usr/bin/python3
"""Sidebar widgets: pick the widgets you want (60+), put them in the sidebar or on the desktop, order them, choose the side and the width."""
import sys
sys.path.insert(0, "/usr/lib/lmg")
from lmgcommon import *
import sidebar_layout as SL
import sidebar_widgets as SW

class Editor(Gtk.Window):
    def __init__(self):
        super().__init__(title=SW.tr("Sidebar widgets", "ویجت‌های سایدبار")); self.set_default_size(880, 640); self.set_border_width(0)
        self.known = set(SW.REG); self.cfg = SL.load(self.known)
        # normal window frame (a GTK client-side header bar brings a huge invisible shadow border and odd resizing under this theme)
        main = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); main.set_border_width(14); self.add(main)
        row = Gtk.Box(spacing=12); main.pack_start(row, False, False, 0)
        row.pack_start(Gtk.Label(label=SW.tr("Side", "سمت")), False, False, 0)
        self.side = Gtk.ComboBoxText(); self.side.append("right", SW.tr("Right", "راست")); self.side.append("left", SW.tr("Left", "چپ")); self.side.set_active_id(self.cfg["side"]); self.side.connect("changed", self.on_side); row.pack_start(self.side, False, False, 0)
        row.pack_start(Gtk.Label(label=SW.tr("Width", "عرض")), False, False, 8)
        self.width = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, SL.MIN_W, SL.MAX_W, 10); self.width.set_value(self.cfg["width"]); self.width.set_size_request(220, -1); self.width.connect("value-changed", self.on_width); row.pack_start(self.width, False, False, 0)
        rs = Gtk.Button(label=SW.tr("Back to default", "بازگشت به پیش‌فرض")); rs.connect("clicked", self.reset); row.pack_end(rs, False, False, 0)
        panes = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, position=470); main.pack_start(panes, True, True, 0)
        self.all = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE); sw1 = Gtk.ScrolledWindow(); sw1.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sw1.set_propagate_natural_width(False); sw1.set_min_content_width(260); sw1.add(self.all); panes.pack1(sw1, True, False)
        self.cur = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.cur.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("lmg/widget", Gtk.TargetFlags.SAME_APP, 0)], Gdk.DragAction.MOVE); self.cur.connect("drag-data-received", self.on_drop); sw2 = Gtk.ScrolledWindow(); sw2.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.AUTOMATIC); sw2.set_propagate_natural_width(False); sw2.set_min_content_width(260); sw2.add(self.cur); panes.pack2(sw2, True, False)
        self.status = Gtk.Label(label="", xalign=0); self.status.set_ellipsize(3); self.status.set_max_width_chars(80); main.pack_start(self.status, False, False, 0)
        self.fill()

    def commit(self, msg=""):
        try: SL.save(self.cfg, self.known); self.status.set_text(msg or SW.tr("Saved. The sidebar updates by itself.", "ذخیره شد. سایدبار خودش به‌روز می‌شود."))
        except Exception as e: self.status.set_text(str(e))

    def on_side(self, c): self.cfg["side"] = c.get_active_id() or "right"; self.commit()
    def on_width(self, s): self.cfg["width"] = int(s.get_value()); self.commit()
    def reset(self, *_): self.cfg = SL.normalize(None, self.known); self.side.set_active_id("right"); self.width.set_value(SL.DEF_W); self.commit(); self.fill()
    def name(self, wid): r = SW.REG[wid]; return r["fa"] if SW.FA() else r["en"]

    def fill(self):
        for lb in (self.all, self.cur):
            for c in lb.get_children(): lb.remove(c)
        where = {w["id"]: w["where"] for w in self.cfg["widgets"]}
        for cid, en, fa in SW.CATS:
            h = Gtk.Label(label=fa if SW.FA() else en, xalign=0); h.get_style_context().add_class("lmg-title"); h.set_margin_top(8); h.set_margin_start(8); r = Gtk.ListBoxRow(activatable=False, selectable=False); r.add(h); self.all.add(r)
            for wid, d in SW.REG.items():
                if d["cat"] != cid: continue
                r = Gtk.ListBoxRow(activatable=False, selectable=False); b = Gtk.Box(spacing=8); b.set_border_width(4)
                l = Gtk.Label(label=self.name(wid), xalign=0); l.set_ellipsize(3); b.pack_start(l, True, True, 0)
                cb = Gtk.ComboBoxText(); cb.append("", SW.tr("Off", "خاموش")); cb.append("bar", SW.tr("In sidebar", "در سایدبار")); cb.append("desktop", SW.tr("On desktop", "روی دسکتاپ")); cb.set_active_id(where.get(wid, ""))
                cb.connect("changed", lambda c, w=wid: self.setw(w, c.get_active_id())); b.pack_end(cb, False, False, 0); r.add(b); self.all.add(r)
        n = 0
        for w in self.cfg["widgets"]:
            r = Gtk.ListBoxRow(activatable=False, selectable=False); b = Gtk.Box(spacing=4); b.set_border_width(4)
            l = Gtk.Label(label=("🖥 " if w["where"] == "desktop" else "▤ ") + self.name(w["id"]), xalign=0); l.set_ellipsize(3); b.pack_start(l, True, True, 0)
            for txt, d in (("▲", -1), ("▼", 1)):
                bt = Gtk.Button(label=txt); bt.set_relief(Gtk.ReliefStyle.NONE); bt.connect("clicked", lambda _b, wid=w["id"], dd=d: (SL.move(self.cfg, wid, dd), self.commit(), self.fill())); b.pack_end(bt, False, False, 0)
            x = Gtk.Button(label="✕"); x.set_relief(Gtk.ReliefStyle.NONE); x.connect("clicked", lambda _b, wid=w["id"]: self.setw(wid, "")); b.pack_end(x, False, False, 0)
            if w["where"] == "desktop":
                for k, lab in (("y", "Y"), ("x", "X")):   # pack_end: Y first so that X shows left of Y
                    sp = Gtk.SpinButton.new_with_range(-500, 8000, 10); sp.set_value(w.get(k, 80)); sp.set_tooltip_text(SW.tr("Position on the screen (pixels). You can also drag the widget itself on the desktop.", "جای ویجت روی صفحه (پیکسل). می‌توانید خود ویجت را هم روی دسکتاپ بکشید."))
                    sp.connect("value-changed", lambda s_, wid=w["id"], kk=k: self.setpos(wid, kk, int(s_.get_value()))); b.pack_end(sp, False, False, 0); b.pack_end(Gtk.Label(label=lab), False, False, 0)
            hd = Gtk.Label(label="⠿"); hd.set_tooltip_text(SW.tr("Drag to change the order", "برای تغییر ترتیب بکشید")); b.pack_start(hd, False, False, 0); b.reorder_child(hd, 0)
            r.wid = w["id"]; r.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, [Gtk.TargetEntry.new("lmg/widget", Gtk.TargetFlags.SAME_APP, 0)], Gdk.DragAction.MOVE)
            r.connect("drag-data-get", lambda row, ctx, data, info, t: data.set(data.get_target(), 8, row.wid.encode()))
            r.add(b); self.cur.add(r); n += 1
        if not n: self.cur.add(Gtk.Label(label=SW.tr("Nothing here yet. Choose widgets on the left.", "هنوز چیزی نیست. از سمت چپ ویجت انتخاب کنید."), margin=20))
        self.all.show_all(); self.cur.show_all()

    def on_drop(self, lb, ctx, x, y, data, info, t):
        row = lb.get_row_at_y(y); wid = bytes(data.get_data()).decode(errors="ignore")
        if row is not None and getattr(row, "wid", None) and wid in SW.REG: SL.reorder(self.cfg, wid, row.wid); self.commit(); GLib.idle_add(self.fill)
        Gtk.drag_finish(ctx, True, False, t)

    def setpos(self, wid, k, v):
        w = next((w for w in self.cfg["widgets"] if w["id"] == wid), None)
        if w: w[k] = v; self.commit()

    def setw(self, wid, where):
        cur = next((w["where"] for w in self.cfg["widgets"] if w["id"] == wid), "")
        if (where or "") == cur: return
        SL.set_widget(self.cfg, wid, where or None); self.commit(); GLib.idle_add(self.fill)

def main():
    s = load_settings(); init_i18n(s); load_css()
    e = Editor(); e.connect("destroy", Gtk.main_quit); e.show_all(); Gtk.main()

if __name__ == "__main__": main()
