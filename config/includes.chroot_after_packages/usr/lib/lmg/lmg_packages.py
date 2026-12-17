#!/usr/bin/python3
"""LMG Package Manager: a graphical `apt`. Search, install and remove packages; system packages are locked."""
import os, subprocess, sys
sys.path.insert(0, "/usr/lib/lmg")
from lmgcommon import *

BASE_LIST = SHARE + "/base-packages.txt"

def read_base():
    try: return set(l.strip() for l in open(BASE_LIST) if l.strip())
    except Exception: return set()

def read_installed():
    out = {}
    r = subprocess.run(["dpkg-query", "-W", "-f", "${Package}\t${Version}\t${db:Status-Abbrev}\n"], capture_output=True, text=True)
    for l in r.stdout.splitlines():
        p = l.split("\t")
        if len(p) == 3 and p[2].startswith("ii"): out[p[0]] = p[1]
    return out

def read_all():
    r = subprocess.run(["apt-cache", "search", "."], capture_output=True, text=True, env=dict(os.environ, LC_ALL="C"))
    res = []
    for l in r.stdout.splitlines():
        n, _, d = l.partition(" - ")
        if n: res.append((n, d))
    return res

class Win(Gtk.Window):
    MAX_ROWS = 300

    def __init__(self):
        super().__init__(title=t("pm_title")); self.set_default_size(1040, 680); self.set_icon_name("lmg-packages")
        self.base, self.inst, self.busy, self.mode_id = read_base(), {}, False, "inst"
        self.rows, self.low, self.timer, self.sel = [], [], 0, None
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for m in ("start", "end", "top", "bottom"): getattr(root, "set_margin_" + m)(16)
        self.add(root)
        root.pack_start(heading(t("pm_title"), t("pm_sub")), False, False, 0)
        # search + filter chips + refresh
        bar = Gtk.Box(spacing=10)
        self.entry = Gtk.SearchEntry(placeholder_text=t("pm_search")); self.entry.connect("search-changed", lambda *_: self.later())
        bar.pack_start(self.entry, True, True, 0)
        chips = Gtk.Box(); chips.get_style_context().add_class("linked"); self.chips = {}
        grp = None
        for k, v in (("inst", "pm_installed"), ("avail", "pm_available"), ("all", "pm_all")):
            b_ = Gtk.RadioButton.new_with_label_from_widget(grp, t(v)); b_.set_mode(False); grp = grp or b_
            b_.set_active(k == self.mode_id); b_.connect("toggled", self.on_mode, k); chips.pack_start(b_, False, False, 0); self.chips[k] = b_
        bar.pack_start(chips, False, False, 0)
        self.btn_ref = Gtk.Button(label=t("pm_refresh")); self.btn_ref.connect("clicked", self.on_refresh); bar.pack_start(self.btn_ref, False, False, 0)
        root.pack_start(bar, False, False, 0)
        # list (left) + detail card (right)
        body = Gtk.Box(spacing=14); root.pack_start(body, True, True, 0)
        self.store = Gtk.ListStore(str, str, str, str)   # name, version, status, markup
        tv = Gtk.TreeView(model=self.store, headers_visible=False); self.tv = tv
        tv.set_enable_search(False); tv.set_fixed_height_mode(False)
        rc = Gtk.CellRendererText(ellipsize=3); rc.set_padding(10, 7)
        c = Gtk.TreeViewColumn("", rc, markup=3); c.set_expand(True); tv.append_column(c)
        rs = Gtk.CellRendererText(xalign=1.0); rs.set_padding(12, 7)
        c2 = Gtk.TreeViewColumn("", rs, markup=2); tv.append_column(c2)
        tv.connect("cursor-changed", self.on_sel)
        sw = Gtk.ScrolledWindow(); sw.add(tv); sw.set_vexpand(True); sw.set_hexpand(True)
        sw.get_style_context().add_class("lmg-card"); body.pack_start(sw, True, True, 0)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); card.set_size_request(300, -1)
        card.get_style_context().add_class("lmg-card"); body.pack_start(card, False, False, 0)
        self.d_name = Gtk.Label(xalign=0, wrap=True, selectable=True); self.d_name.get_style_context().add_class("lmg-title")
        self.d_meta = Gtk.Label(xalign=0, wrap=True); self.d_meta.get_style_context().add_class("lmg-sub")
        self.d_desc = Gtk.Label(xalign=0, yalign=0, wrap=True); self.d_desc.set_vexpand(True)
        self.info = Gtk.Label(label=t("pm_loading"), xalign=0, wrap=True); self.info.get_style_context().add_class("lmg-sub")
        self.btn_i = Gtk.Button(label=t("pm_install")); self.btn_i.get_style_context().add_class("suggested-action")
        self.btn_i.connect("clicked", lambda *_: self.act("install")); self.btn_i.set_sensitive(False)
        self.btn_r = Gtk.Button(label=t("pm_remove")); self.btn_r.get_style_context().add_class("destructive-action")
        self.btn_r.connect("clicked", lambda *_: self.act("remove")); self.btn_r.set_sensitive(False)
        for w in (self.d_name, self.d_meta, self.d_desc, self.info, self.btn_i, self.btn_r): card.pack_start(w, w is self.d_desc, True, 0)
        # log in a collapsible area
        ex = Gtk.Expander(label="Log"); self.log = Gtk.TextView(editable=False, monospace=True)
        ls = Gtk.ScrolledWindow(); ls.set_size_request(-1, 130); ls.add(self.log); ex.add(ls); root.pack_start(ex, False, False, 0)
        self.expander = ex
        scrollable_window(self); self.show_all(); self.reload()

    def on_mode(self, b, k):
        if b.get_active(): self.mode_id = k; self.later()

    # data
    def later(self):
        if self.timer: GLib.source_remove(self.timer)
        self.timer = GLib.timeout_add(250, self.show_rows)

    def reload(self):
        self.info.set_text(t("pm_loading"))
        def work(): return read_installed(), read_all()
        def done(res):
            if isinstance(res, Exception): self.info.set_text(str(res)); return
            self.inst, allp = res
            self.rows = []; seen = set()
            for n, d in allp:
                seen.add(n); self.rows.append((n, d))
            for n in self.inst:
                if n not in seen: self.rows.append((n, ""))
            self.low = [(n + " " + (d or "")).lower() for n, d in self.rows]
            self.show_rows()
            self.info.set_text(t("pm_ready").format(len(self.inst), len(allp)))
        in_thread(work, done)

    def show_rows(self):
        self.timer = 0
        q = self.entry.get_text().strip().lower(); m = self.mode_id; out = []; esc = GLib.markup_escape_text
        for (n, d), low in zip(self.rows, self.low):
            isin = n in self.inst
            if m == "inst" and not isin: continue
            if m == "avail" and isin: continue
            if q and q not in low: continue
            col = "#7a8aa8" if n not in self.inst else ("#f5b942" if n in self.base else "#3ddc97")
            mk = "<b>%s</b>\n<span size='small' alpha='65%%'>%s</span>" % (esc(n), esc((d or "")[:110]))
            out.append([n, self.inst.get(n, ""), "<span size='small' foreground='%s'>● %s</span>" % (col, esc(self.status(n))), mk])
            if len(out) >= self.MAX_ROWS: break
        self.tv.set_model(None); self.store.clear()
        for r in out: self.store.append(r)
        self.tv.set_model(self.store)
        return False

    def status(self, n):
        if n in self.base: return t("pm_system")
        return t("pm_installed") if n in self.inst else t("pm_available")

    def current(self):
        m, p = self.tv.get_selection().get_selected()
        return (m[p][0], m) if p else (None, None)

    def on_sel(self, *_):
        n, _m = self.current()
        if not n or self.busy: return
        isin, sysp = n in self.inst, n in self.base
        self.btn_i.set_sensitive(not isin); self.btn_r.set_sensitive(isin and not sysp)
        desc = dict(self.rows).get(n, "")
        self.d_name.set_text(n); self.d_desc.set_text(desc)
        self.d_meta.set_text(self.status(n) + ((" · " + self.inst[n]) if isin else ""))
        self.info.set_text(t("pm_locked") if sysp else "")

    # actions
    def say(self, line):
        b = self.log.get_buffer(); b.insert(b.get_end_iter(), line + "\n")
        self.log.scroll_mark_onscreen(b.get_insert())

    def set_busy(self, on):
        self.busy = on; self.btn_ref.set_sensitive(not on); self.btn_i.set_sensitive(False); self.btn_r.set_sensitive(False)
        if not on: self.on_sel()

    def run_admin(self, args, after):
        self.set_busy(True); self.info.set_text(t("pm_working")); self.expander.set_expanded(True)
        def done(rc):
            self.set_busy(False); after(rc)
        stream_cmd(admin_cmd(*args), self.say, done)

    def on_refresh(self, *_):
        self.run_admin(["pkg-update"], lambda rc: self.reload())

    def act(self, what):
        n, _m = self.current()
        if not n: return
        if what == "install":
            if not confirm(self, t("pm_confirm_install").format(n)): return
            self.run_admin(["pkg-install", n], self.finish)
        else:
            if n in self.base: self.say(t("pm_blocked")); return
            self.set_busy(True); self.info.set_text(t("pm_working")); self.expander.set_expanded(True)
            def plan(): return subprocess.run(admin_cmd("pkg-plan", n), capture_output=True, text=True)
            def got(r):
                self.set_busy(False)
                if isinstance(r, Exception) or r.returncode != 0:
                    self.say((getattr(r, "stderr", "") or str(r)).strip() or t("pm_failed")); return
                extra = [x for x in r.stdout.split() if x != n]
                detail = (t("pm_also") + ": " + ", ".join(extra)) if extra else None
                if confirm(self, t("pm_confirm_remove").format(n), detail): self.run_admin(["pkg-remove", n], self.finish)
            in_thread(plan, got)

    def finish(self, rc):
        self.say(t("pm_done") if rc == 0 else (t("pm_blocked") if rc == 5 else t("pm_failed"))); self.reload()

def main():
    s = load_settings(); init_i18n(s); load_css()
    w = Win(); w.connect("destroy", Gtk.main_quit); Gtk.main()

if __name__ == "__main__":
    main()
