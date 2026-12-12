"""LMG Driver card (used by LMG Check, LMG Gaming and the welcome page): search online -> sizes -> download -> install right away (no restart)."""
import json, os, subprocess, time
from lmgcommon import *
from settings_more import L

INFO = "/var/lib/lmg/driver-info.json"
STATE = "/run/lmg/driver-state.json"


def jread(p):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return {}


def pkg_installed(p):
    try:
        r = subprocess.run(["dpkg-query", "-W", "-f", "${db:Status-Abbrev}", p], capture_output=True, text=True, timeout=5)
        return r.returncode == 0 and r.stdout.strip().startswith("ii")
    except Exception: return False


def pending_items(cat=None):
    """What the last search found and is still not installed (the list can be old: installed things drop out)."""
    out = []
    for it in jread(INFO).get("items", []):
        if cat and it.get("cat") != cat: continue
        if any(not pkg_installed(p) for p in it.get("pkgs", [])): out.append(it)
    return out


class DriverCard(Gtk.Box):
    """cat=None: every group found (drivers, firmware, printer, gaming). cat='gaming': only the gaming tools."""
    def __init__(self, cat=None, title=None, sub=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.cat = cat; self._timer = 0; self._busy = False; self.checks = {}
        self.get_style_context().add_class("lmg-card"); self.set_border_width(0)
        h = Gtk.Label(label=title or L("LMG Driver", "LMG Driver"), xalign=0); h.get_style_context().add_class("lmg-title"); self.pack_start(h, False, False, 0)
        s = Gtk.Label(label=sub or L("Looks online for the drivers, firmware and gaming tools that fit this computer, shows their size, and installs them right here, without a restart.",
                                      "درایور، firmware و ابزارهای بازیِ مناسب این رایانه را آنلاین پیدا می‌کند، حجمشان را نشان می‌دهد و همین‌جا بدون ری‌استارت نصب می‌کند."), xalign=0, wrap=True)
        s.get_style_context().add_class("lmg-sub"); self.pack_start(s, False, False, 0)
        self.status = Gtk.Label(label="", xalign=0, wrap=True); self.pack_start(self.status, False, False, 0)
        self.listbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); self.pack_start(self.listbox, False, False, 0)
        self.bar = Gtk.ProgressBar(show_text=True); self.bar.set_no_show_all(True); self.pack_start(self.bar, False, False, 0)
        row = Gtk.Box(spacing=8)
        self.b_scan = Gtk.Button(label=L("Search online", "جستجوی آنلاین")); self.b_scan.connect("clicked", self.scan)
        self.b_dl = Gtk.Button(label=L("Download", "دانلود")); self.b_dl.get_style_context().add_class("suggested-action"); self.b_dl.connect("clicked", self.download); self.b_dl.set_no_show_all(True)
        self.b_inst = Gtk.Button(label=L("Install now", "نصب همین حالا")); self.b_inst.get_style_context().add_class("suggested-action"); self.b_inst.connect("clicked", self.install); self.b_inst.set_no_show_all(True)
        for b in (self.b_scan, self.b_dl, self.b_inst): row.pack_start(b, False, False, 0)
        self.pack_start(row, False, False, 0)
        self.refresh()

    # -------------------------------------------------------------- show state
    def start(self):
        if not self._timer: self._timer = GLib.timeout_add(1000, self._tick)
        self.refresh()

    def stop(self):
        if self._timer: GLib.source_remove(self._timer); self._timer = 0

    def _tick(self):
        self.refresh(); return True

    def _items(self):
        its = [it for it in jread(INFO).get("items", []) if not self.cat or it.get("cat") == self.cat]
        return [it for it in its if any(not pkg_installed(p) for p in it.get("pkgs", []))]

    def refresh(self):
        st, info = jread(STATE), jread(INFO)
        phase = st.get("phase", "idle")
        its = self._items()
        selected = [i for i in its if self.checks.get(i["id"], None) is None or self.checks[i["id"]].get_active()]
        sel_size = sum(int(i.get("size") or 0) for i in selected)
        downloaded = bool(selected) and all(int(i.get("size") or 0) == 0 for i in selected)      # nothing left to download for what is ticked
        if is_live():
            self.status.set_text(L("Drivers can be installed after LMG OS is installed (not in the live session).", "درایورها بعد از نصب LMG OS قابل نصب‌اند (نه در حالت لایو).")); self.b_scan.set_sensitive(False)
            self.b_dl.hide(); self.b_inst.hide(); self.bar.hide(); return
        show_dl = show_inst = False; bar = None
        if self._busy or phase == "checking":
            self.status.set_text(L("Searching online…", "در حال جستجوی آنلاین…"))
        elif phase == "downloading":
            self.status.set_text(L("Downloading…", "در حال دانلود…")); bar = float(st.get("percent") or 0)
        elif phase == "installing":
            self.status.set_text(L("Installing… you can keep working.", "در حال نصب… می‌توانید به کارتان ادامه دهید.") + ("  " + st.get("text", "") if st.get("text") else "")); bar = float(st.get("percent") or 0)
        elif phase == "done" and not its:
            self.status.set_text(L("Installed and ready - no restart needed.", "نصب شد و آماده است - ری‌استارت لازم نیست.") + (
                "\n" + L("The new graphics driver starts working the next time you start the computer; everything else works now.", "درایور گرافیک جدید در اولین روشن‌شدن بعدی فعال می‌شود؛ بقیه همین الان کار می‌کنند.") if st.get("reboot_hint") else ""))
        elif phase == "error" and st.get("error") in ("install", "protected", "nothing"):
            self.status.set_text(L("The install did not finish: ", "نصب کامل نشد: ") + (st.get("message") or "")[-300:]); show_inst = bool(its)
        elif phase == "error" and st.get("error") == "download":
            self.status.set_text(L("The download failed. Check the internet and try again.", "دانلود ناموفق بود. اینترنت را بررسی کنید و دوباره امتحان کنید.")); show_dl = bool(its)
        elif info.get("error") in ("offline", "busy", "slow"):
            msg = {"offline": L("No internet connection.", "اتصال اینترنت نیست."), "busy": L("The package system is busy. Try again in a minute.", "سیستم بسته‌ها مشغول است. یک دقیقه دیگر امتحان کنید."),
                   "slow": L("The server is not answering.", "سرور پاسخ نمی‌دهد.")}[info["error"]]
            self.status.set_text(msg)
        elif info.get("checked") and not its:
            self.status.set_text(L("Everything this computer needs is already installed.", "هر چیزی که این رایانه لازم دارد از قبل نصب است."))
        elif its:
            tot = human(sel_size) if sel_size else L("already downloaded", "قبلاً دانلود شده")
            self.status.set_text((L("Ready to install", "آمادهٔ نصب") if downloaded else L("Found for this computer", "پیدا شده برای این رایانه")) + "  ·  " + tot)
            show_inst = downloaded; show_dl = not downloaded
        else:
            self.status.set_text(L("Not searched yet.", "هنوز جستجو نشده."))
        sig = (tuple((i["id"], i.get("size")) for i in its), phase in ("downloading", "installing"), downloaded)
        if sig != getattr(self, "_sig", None):             # rebuild the list only when something changed (no flicker, ticks stay)
            self._sig = sig
            for c in self.listbox.get_children(): self.listbox.remove(c)
        elif True:
            its = []
        if its and phase not in ("downloading", "installing"):
            for it in its:
                r = Gtk.Box(spacing=8)
                ck = Gtk.CheckButton(label=(it["fa"] if current_language() == "fa" else it["en"]))
                ck.set_active(True if it["id"] not in self.checks else self.checks[it["id"]].get_active())
                ck.set_sensitive(not downloaded)
                self.checks[it["id"]] = ck
                sz = Gtk.Label(label=human(it["size"]) if it.get("size") else "", xalign=1); sz.get_style_context().add_class("lmg-sub")
                r.pack_start(ck, True, True, 0); r.pack_end(sz, False, False, 0)
                self.listbox.pack_start(r, False, False, 0)
            self.listbox.show_all()
        if bar is None: self.bar.hide()
        else: self.bar.set_fraction(max(0.0, min(1.0, bar / 100.0))); self.bar.set_text("%d%%" % int(bar)); self.bar.show()
        self.b_dl.set_visible(show_dl); self.b_inst.set_visible(show_inst)
        self.b_scan.set_sensitive(not self._busy and phase not in ("checking", "downloading", "installing"))

    # -------------------------------------------------------------- actions
    def scan(self, *_):
        self._busy = True; self.refresh()
        def done(rc): self._busy = False; self.refresh()
        stream_cmd(admin_cmd("driver-scan"), lambda s: None, done)

    def chosen(self):
        return [i for i, c in self.checks.items() if c.get_active()]

    def download(self, *_):
        ids = self.chosen()
        if not ids: return
        stream_cmd(admin_cmd("driver-download", *ids), lambda s: None, lambda rc: self.refresh())

    def install(self, *_):
        top = self.get_toplevel()
        if not confirm(top, L("Install now?", "الان نصب شود؟"),
                       L("The drivers are installed right here, no restart. The screen or Wi-Fi may blink for a second. Please do not turn the computer off.",
                         "درایورها همین‌جا و بدون ری‌استارت نصب می‌شوند. ممکن است صفحه یا وای‌فای یک لحظه قطع و وصل شود. رایانه را خاموش نکنید.")):
            return
        self.b_inst.set_sensitive(False); self._out = []
        def done(rc):
            self.b_inst.set_sensitive(True)
            if rc != 0: self.status.set_text(L("Could not start: ", "شروع نشد: ") + " ".join(self._out[-2:]))
        stream_cmd(admin_cmd("driver-install"), lambda s: self._out.append(s), done)
