#!/usr/bin/python3
"""LMG Repair: the recovery environment (opens by itself from the boot menu entry "LMG OS Repair Options", or from the live USB).
  lmg-repair            graphical screen with animations and a percent display
  lmg-repair --light    the same without animations (also used automatically with safe graphics)
  lmg-repair --tui      text screen for when no graphics can start"""
import os, subprocess, sys, threading, time
sys.path.insert(0, "/usr/lib/lmg"); sys.path.insert(0, "/usr/lib/lmg/modules")
import repair_lib as R, recovery_lib as RC, backup_lib as B

STEPS = ["check", "open", "files", "packages", "bootfiles", "bootloader", "done"]
LABEL = {"check": ("Checking the disk", "بررسی دیسک"), "open": ("Opening the installed system", "باز کردن سیستم نصب‌شده"),
         "files": ("Replacing damaged system files", "جایگزینی فایل‌های خراب سیستم"), "packages": ("Setting up packages", "تنظیم بسته‌ها"),
         "bootfiles": ("Rebuilding the start files", "ساخت دوبارهٔ فایل‌های شروع"), "bootloader": ("Repairing the boot loader", "ترمیم بوت‌لودر"),
         "done": ("Finished", "پایان")}

def restart(): subprocess.Popen(["systemctl", "reboot"])
def poweroff(): subprocess.Popen(["systemctl", "poweroff"])

def media_dirs():
    out = ["/media", "/mnt"]
    for base in ("/media", "/run/media"):
        try:
            for u in os.listdir(base):
                p = os.path.join(base, u); out.append(p)
                try: out += [os.path.join(p, d) for d in os.listdir(p)]
                except OSError: pass
        except OSError: pass
    out += [m for m, _l, _s in B.destinations()]
    return [d for d in dict.fromkeys(out) if os.path.isdir(d)]

def job_continue(dev):
    import setup_upgrade as U
    m = U.mount_target(dev)
    try: RC.reset_boot_counter(U.TARGET)
    finally: U.umount_target(m)
    return True, ""

def job_backup(dev, dest, progress):
    import setup_upgrade as U
    m = U.mount_target(dev)
    try:
        homes = [os.path.join(U.TARGET, "home", d) for d in sorted(os.listdir(U.TARGET + "/home")) if os.path.isdir(os.path.join(U.TARGET, "home", d))]
        return B.create(dest, homes, lambda p, t: progress(p, "files", t))
    finally: U.umount_target(m)

def job_restore(dev, entry, progress):
    import setup_upgrade as U
    m = U.mount_target(dev)
    try:
        archive = entry if isinstance(entry, str) else entry["path"]
        if not isinstance(entry, str) and entry.get("dev") == dev and entry.get("rel"): archive = os.path.join(U.TARGET, entry["rel"])   # it sits on the installed system itself
        return B.restore(archive, U.TARGET, lambda p, t: progress(p, "files", t))
    finally: U.umount_target(m)

# ------------------------------------------------------------------ text screen
def tui():
    def bar(p, k, t):
        n = int(30 * p / 100); sys.stdout.write("\r[%s%s] %3d%%  %s            " % ("#" * n, "." * (30 - n), p, LABEL.get(k, (k,))[0])); sys.stdout.flush()
    print("\n=== LMG OS Repair (text mode) ===\n")
    try: installs = R.find_installs()
    except Exception as e: installs = []; print("Could not search the disks:", e)
    dev = R.cmdline_root() or (installs[0]["dev"] if installs else None)
    if len(installs) > 1 and not R.cmdline_root():
        for i, x in enumerate(installs): print(" %d) %s  LMG OS %s  %s" % (i + 1, x["dev"], x["version"], x["host"]))
        dev = installs[max(0, min(len(installs) - 1, int(input("Which one? ") or 1) - 1))]["dev"]
    if not dev: print("No installed LMG OS was found."); dev = input("Device (e.g. /dev/sda2), or empty for a shell: ").strip()
    while True:
        print("\n 1) Repair LMG OS (replace damaged files, keep all data)\n 2) Repair the boot loader only\n 3) Restore a backup\n 4) Start LMG OS now\n 5) Shell\n 6) Restart   7) Power off")
        c = input("> ").strip()
        if c == "1" and dev: print(); ok, msg = R.run_repair(dev, bar); print("\n" + ("Done." if ok else "FAILED: " + msg))
        elif c == "2" and dev: ok, msg = R.bootloader_only(dev, bar); print("\n" + ("Done." if ok else "FAILED: " + msg))
        elif c == "3" and dev:
            found, _m = R.scan_backups(dev)
            for i, b in enumerate(found): print(" %d) %s  (%s)" % (i + 1, b["path"], time.strftime("%F %H:%M", time.localtime(b["date"]))))
            if found:
                b = found[max(0, min(len(found) - 1, int(input("Which one? ") or 1) - 1))]; ok, msg = job_restore(dev, b, bar); print("\n" + ("Done." if ok else "FAILED: %s" % (msg,)))
            else: print("No backup was found on the connected drives.")
        elif c == "4" and dev: job_continue(dev); restart(); return
        elif c == "5": subprocess.run(["/bin/bash", "-l"])
        elif c == "6": restart(); return
        elif c == "7": poweroff(); return

# ------------------------------------------------------------------ graphical screen
def gui(light=False, run=True):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk, GLib
    import math
    from lmgcommon import load_settings, init_i18n, load_css, heading, card
    from settings_more import L
    s = load_settings(); init_i18n(s); load_css()
    if light: Gtk.Settings.get_default().set_property("gtk-enable-animations", False)

    class Ring(Gtk.DrawingArea):
        """The LMG ring: turns while a job runs (a plain disc in light mode)."""
        def __init__(self):
            super().__init__(); self.set_size_request(150, 150); self.t = 0.0; self.busy = False; self.pct = 0
            self.connect("draw", self.draw)
            if not light: GLib.timeout_add(40, self.tick)
        def tick(self):
            if self.busy: self.t += 0.07; self.queue_draw()
            return True
        def draw(self, w, cr):
            W, H = w.get_allocated_width(), w.get_allocated_height(); cx, cy, r = W / 2, H / 2, min(W, H) / 2 - 10
            cr.set_line_width(7); cr.set_source_rgba(0.1, 0.2, 0.38, 1); cr.arc(cx, cy, r, 0, 2 * math.pi); cr.stroke()
            cr.set_source_rgba(0.18, 0.55, 1, 1); cr.set_line_cap(1)
            if self.busy and not light: cr.arc(cx, cy, r, self.t, self.t + 1.9)
            else: cr.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * self.pct / 100)
            cr.stroke()
            cr.set_source_rgba(0.9, 0.95, 1, 1); cr.select_font_face("Sans", 0, 1); cr.set_font_size(r * 0.52)
            txt = "%d%%" % self.pct if self.busy or self.pct else "LMG"
            ext = cr.text_extents(txt); cr.move_to(cx - ext.width / 2 - ext.x_bearing, cy - ext.height / 2 - ext.y_bearing); cr.show_text(txt)

    class Win(Gtk.Window):
        def __init__(self):
            super().__init__(title="LMG OS Repair"); self.set_default_size(1000, 680); self.maximize(); self.set_icon_name("lmg-repair")
            cl = open("/proc/cmdline").read().split()
            if any(k in cl for k in ("lmg.repair", "lmg.recovery")): self.fullscreen(); self.set_decorated(False); self.set_keep_above(True); self.connect("delete-event", lambda *a: True)   # cannot be closed: only Restart / Power off leave it
            elif "boot=live" in cl: self.fullscreen(); self.set_keep_above(True)   # started from the live desktop: still a full screen, like Windows recovery (Esc / the close button inside returns)
            self.installs = []; self.dev = R.cmdline_root(); self.job = None
            self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE if light else Gtk.StackTransitionType.CROSSFADE); self.add(self.stack)
            self.stack.add_named(self.menu_page(), "menu"); self.stack.add_named(self.job_page(), "job")
            self.show_all(); self.refresh()

        # --- pages
        def menu_page(self):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
            for m in ("start", "end", "top", "bottom"): getattr(box, "set_margin_" + m)(28)
            self.ring0 = Ring(); box.pack_start(self.ring0, False, False, 0)
            box.pack_start(heading("LMG OS " + L("Repair", "ترمیم"), L("Something kept LMG OS from starting? Pick what to do. Your files stay safe.", "چیزی جلوی روشن شدن LMG OS را گرفته؟ انتخاب کن چه کنیم. فایل‌هایت سالم می‌مانند.")), False, False, 0)
            self.which = Gtk.ComboBoxText(); self.which.connect("changed", lambda c: setattr(self, "dev", c.get_active_id() or self.dev)); box.pack_start(self.which, False, False, 0)
            self.msg = Gtk.Label(label="", xalign=0, wrap=True); self.msg.get_style_context().add_class("lmg-sub"); box.pack_start(self.msg, False, False, 0)
            grid = Gtk.Grid(column_spacing=14, row_spacing=14, column_homogeneous=True); box.pack_start(grid, True, True, 0)
            items = [("▶", L("Start LMG OS", "روشن کردن LMG OS"), L("Try to start normally now", "الان به‌طور عادی روشن شود"), self.a_continue),
                     ("🛠", L("Repair LMG OS", "ترمیم LMG OS"), L("Replace damaged system files with healthy ones. Your data stays.", "فایل‌های خراب سیستم با فایل سالم عوض می‌شوند. اطلاعات می‌ماند."), self.a_repair),
                     ("🗂", L("Restore a backup", "بازیابی بک‌آپ"), L("Put a saved backup back", "بک‌آپ ذخیره‌شده را برگردان"), self.a_restore),
                     ("💾", L("Back up my files", "بک‌آپ از فایل‌هایم"), L("Save your files to a drive first", "اول فایل‌هایت را روی یک درایو ذخیره کن"), self.a_backup),
                     ("⌨", L("Terminal", "ترمینال"), L("A command line inside your installed system", "خط فرمان داخل سیستم نصب‌شده"), self.a_terminal),
                     ("⚙", L("Fix the boot loader", "ترمیم بوت‌لودر"), L("Reinstall the start-up program of the disk", "برنامهٔ شروع دیسک دوباره نصب شود"), self.a_boot),
                     ("⟳", L("Restart", "راه‌اندازی دوباره"), "", lambda *_: restart()), ("⏻", L("Power off", "خاموش کردن"), "", lambda *_: poweroff())]
            for i, (ic, t, d, cb) in enumerate(items):
                b = Gtk.Button(); b.get_style_context().add_class("lmg-tile")
                v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); v.set_margin_top(10); v.set_margin_bottom(10)
                l1 = Gtk.Label(); l1.set_markup("<span size='xx-large'>%s</span>" % ic); l2 = Gtk.Label(); l2.set_markup("<b>%s</b>" % GLib.markup_escape_text(t)); l3 = Gtk.Label(label=d, wrap=True); l3.get_style_context().add_class("lmg-sub")
                for x in (l1, l2, l3): v.pack_start(x, False, False, 0)
                b.add(v); b.connect("clicked", cb); grid.attach(b, i % 4, i // 4, 1, 1)
            return box

        def job_page(self):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); box.set_valign(Gtk.Align.CENTER)
            for m in ("start", "end"): getattr(box, "set_margin_" + m)(60)
            self.ring = Ring(); self.ring.set_halign(Gtk.Align.CENTER); box.pack_start(self.ring, False, False, 0)
            self.j_title = Gtk.Label(); self.j_title.get_style_context().add_class("lmg-title"); box.pack_start(self.j_title, False, False, 0)
            self.bar = Gtk.ProgressBar(); self.bar.set_show_text(False); box.pack_start(self.bar, False, False, 0)
            self.steps = {}; sb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); sb.set_halign(Gtk.Align.CENTER)
            for k in STEPS:
                l = Gtk.Label(xalign=0); l.set_text("○  " + L(*LABEL[k])); self.steps[k] = l; sb.pack_start(l, False, False, 0)
            box.pack_start(sb, False, False, 0)
            self.j_detail = Gtk.Label(label=""); self.j_detail.get_style_context().add_class("lmg-sub"); self.j_detail.set_ellipsize(3); box.pack_start(self.j_detail, False, False, 0)
            self.j_result = Gtk.Label(wrap=True); box.pack_start(self.j_result, False, False, 0)
            self.j_buttons = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER); box.pack_start(self.j_buttons, False, False, 0)
            return box

        # --- state
        def refresh(self):
            self.msg.set_text(L("Looking for LMG OS on this computer...", "در حال جستجوی LMG OS روی این کامپیوتر..."))
            def work():
                try: return R.find_installs()
                except Exception as e: return e
            def done(res):
                self.installs = [] if isinstance(res, Exception) else res
                self.which.remove_all()
                for x in self.installs: self.which.append(x["dev"], "%s  -  LMG OS %s  %s" % (x["dev"], x["version"], x["host"]))
                if self.installs:
                    ids = [x["dev"] for x in self.installs]; self.which.set_active_id(self.dev if self.dev in ids else ids[0]); self.dev = self.which.get_active_id()
                    self.msg.set_text(L("Installed LMG OS found. Choose below what to do.", "LMG OS نصب‌شده پیدا شد. پایین انتخاب کن چه کنیم."))
                else: self.msg.set_text(L("No installed LMG OS was found. You can still open a terminal.", "LMG OS نصب‌شده‌ای پیدا نشد. هنوز می‌توانی ترمینال باز کنی."))
                return False
            threading.Thread(target=lambda: GLib.idle_add(done, work()), daemon=True).start()

        def need_dev(self):
            if not self.dev: self.msg.set_text(L("Pick an installed system first.", "اول یک سیستم نصب‌شده انتخاب کن.")); return False
            return True

        def ask(self, text, detail=None):
            d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO, text=text)
            if detail: d.format_secondary_text(detail)
            r = d.run(); d.destroy(); return r == Gtk.ResponseType.YES

        def start_job(self, title, fn, after_buttons=True):
            self.j_title.set_text(title); self.j_result.set_text(""); self.j_detail.set_text(""); self.bar.set_fraction(0); self.ring.pct = 0; self.ring.busy = True
            for k, l in self.steps.items(): l.set_text("○  " + L(*LABEL[k]))
            for c in self.j_buttons.get_children(): self.j_buttons.remove(c)
            self.cur = None; self.stack.set_visible_child_name("job")
            def progress(p, key, text=""): GLib.idle_add(self.on_progress, int(p), key, text)
            def work():
                try: ok, msg = fn(progress)
                except Exception as e: ok, msg = False, str(e)
                GLib.idle_add(self.on_done, ok, msg)
            threading.Thread(target=work, daemon=True).start()

        def on_progress(self, p, key, text):
            self.bar.set_fraction(p / 100.0); self.ring.pct = p; self.ring.queue_draw()
            if key in self.steps and key != self.cur:
                order = STEPS.index(key)
                for i, k in enumerate(STEPS):
                    self.steps[k].set_text(("✔  " if i < order else ("●  " if i == order else "○  ")) + L(*LABEL[k]))
                self.cur = key
            if text: self.j_detail.set_text(text)
            return False

        def on_done(self, ok, msg):
            self.ring.busy = False; self.ring.pct = 100 if ok else self.ring.pct; self.ring.queue_draw()
            if ok:
                for k in STEPS: self.steps[k].set_text("✔  " + L(*LABEL[k]))
                self.bar.set_fraction(1.0); self.j_result.set_markup("<span size='large' foreground='#3ddc97'>%s</span>" % GLib.markup_escape_text(L("Done.", "انجام شد.") + ((" " + str(msg)) if msg else "")))
            else: self.j_result.set_markup("<span foreground='#ff6b6b'>%s</span>" % GLib.markup_escape_text(L("It did not work: ", "انجام نشد: ") + str(msg)))
            b1 = Gtk.Button(label=L("Back", "بازگشت")); b1.connect("clicked", lambda *_: self.stack.set_visible_child_name("menu")); self.j_buttons.pack_start(b1, False, False, 0)
            if ok:
                b2 = Gtk.Button(label=L("Start LMG OS", "روشن کردن LMG OS")); b2.get_style_context().add_class("suggested-action"); b2.connect("clicked", self.a_continue); self.j_buttons.pack_start(b2, False, False, 0)
            self.j_buttons.show_all(); return False

        # --- actions
        def a_continue(self, *_):
            if not self.need_dev(): return
            def fn(pr):
                pr(30, "open"); job_continue(self.dev); pr(100, "done"); restart(); return True, ""
            self.start_job(L("Starting LMG OS", "روشن کردن LMG OS"), fn)

        def a_repair(self, *_):
            if not self.need_dev(): return
            if not self.ask(L("Repair LMG OS?", "LMG OS ترمیم شود؟"), L("Damaged system files are replaced with healthy ones. Your files, accounts and programs stay. This can take several minutes.", "فایل‌های خراب سیستم با فایل سالم عوض می‌شوند. فایل‌ها، حساب‌ها و برنامه‌هایت می‌مانند. چند دقیقه طول می‌کشد.")): return
            self.start_job(L("Repairing LMG OS", "در حال ترمیم LMG OS"), lambda pr: R.run_repair(self.dev, pr))

        def a_boot(self, *_):
            if self.need_dev(): self.start_job(L("Repairing the boot loader", "ترمیم بوت‌لودر"), lambda pr: R.bootloader_only(self.dev, pr))

        def a_terminal(self, *_):
            try:
                if self.dev: subprocess.Popen(R.terminal_in_system(self.dev))
                else: subprocess.Popen(["xfce4-terminal"])
            except Exception as e: self.msg.set_text(str(e))

        def pick_file(self, title):
            d = Gtk.FileChooserDialog(title=title, parent=self, action=Gtk.FileChooserAction.OPEN)
            d.add_buttons(L("Cancel", "لغو"), Gtk.ResponseType.CANCEL, L("Open", "باز کردن"), Gtk.ResponseType.OK)
            f = Gtk.FileFilter(); f.set_name("LMG backup"); f.add_pattern("lmg-backup-*.tar.gz"); d.add_filter(f); d.set_current_folder("/")
            r = d.run(); p = d.get_filename(); d.destroy(); return p if r == Gtk.ResponseType.OK else None

        def a_restore(self, *_):
            if not self.need_dev(): return
            self.msg.set_text(L("Looking for your backups on all drives...", "در حال جستجوی بک‌آپ‌ها روی همه درایوها..."))
            def work():
                try: return R.scan_backups(self.dev)
                except Exception as e: return e
            def done(res):
                self.msg.set_text("")
                found, mounts = ([], []) if isinstance(res, Exception) else res
                self.scan_mounts = getattr(self, "scan_mounts", []) + mounts
                entry = None
                if found:
                    d = Gtk.Dialog(title=L("Choose a backup", "یک بک‌آپ انتخاب کن"), transient_for=self, modal=True)
                    cb = Gtk.ComboBoxText()
                    for i, b in enumerate(found): cb.append(str(i), "%s  -  %s  (%s)" % (time.strftime("%F %H:%M", time.localtime(b["date"])), b["host"] or "?", os.path.basename(b["path"])))
                    cb.set_active(0); d.get_content_area().pack_start(Gtk.Label(label=L("Found %d backup(s). Newest first:" % len(found), "%d بک‌آپ پیدا شد. جدیدترین اول:" % len(found)), xalign=0), False, False, 8)
                    d.get_content_area().pack_start(cb, False, False, 8); d.add_button(L("Browse...", "انتخاب دستی..."), 2); d.add_button(L("Cancel", "لغو"), Gtk.ResponseType.CANCEL); d.add_button("OK", Gtk.ResponseType.OK)
                    d.show_all(); r = d.run(); i = cb.get_active_id(); d.destroy()
                    if r == Gtk.ResponseType.OK and i is not None: entry = found[int(i)]
                    elif r == 2:
                        p = self.pick_file(L("Find a backup file", "فایل بک‌آپ را پیدا کن")); entry = {"path": p, "dev": "", "rel": ""} if p else None
                else:
                    self.ask(L("No backup was found", "بک‌آپی پیدا نشد"), L("No LMG backup file was found on any drive. You can choose one by hand.", "فایل بک‌آپ LMG روی هیچ درایوی پیدا نشد. می‌توانی دستی انتخاب کنی."))
                    p = self.pick_file(L("Find a backup file", "فایل بک‌آپ را پیدا کن")); entry = {"path": p, "dev": "", "rel": ""} if p else None
                if not entry or not entry.get("path"): return False
                if self.ask(L("Restore this backup?", "این بک‌آپ بازیابی شود؟"), L("Files from the backup replace files with the same name. Other files stay.", "فایل‌های بک‌آپ جای فایل‌های هم‌نام را می‌گیرند. بقیه می‌مانند.")):
                    self.start_job(L("Restoring the backup", "بازیابی بک‌آپ"), lambda pr: job_restore(self.dev, entry, pr))
                return False
            threading.Thread(target=lambda: GLib.idle_add(done, work()), daemon=True).start()

        def a_backup(self, *_):
            if not self.need_dev(): return
            d = Gtk.FileChooserDialog(title=L("Where should the backup go? (an external drive is best)", "بک‌آپ کجا ذخیره شود؟ (درایو خارجی بهتر است)"), parent=self, action=Gtk.FileChooserAction.SELECT_FOLDER)
            d.add_buttons(L("Cancel", "لغو"), Gtk.ResponseType.CANCEL, L("Back up here", "اینجا بک‌آپ بگیر"), Gtk.ResponseType.OK); d.set_current_folder("/media")
            r = d.run(); dest = d.get_filename(); d.destroy()
            if r == Gtk.ResponseType.OK and dest: self.start_job(L("Backing up your files", "بک‌آپ از فایل‌ها"), lambda pr: job_backup(self.dev, dest, pr))

    w = Win()
    if not run: return w
    w.connect("destroy", Gtk.main_quit); Gtk.main()

def main(argv):
    if "--tui" in argv: return tui()
    gui(light="--light" in argv or R.is_safe_mode())

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
