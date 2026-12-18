#!/usr/bin/python3
"""LMG App Installer: pick (or drop, or double-click) a Linux app file and install it. .deb, AppImage, .run/.sh, Flatpak files, portable .tar/.zip archives."""
import os, sys, threading
sys.path.insert(0, "/usr/lib/lmg")
from lmgcommon import *
import appinstall as A

def L(en, fa): return fa if current_language() == "fa" else en

class Win(Gtk.Window):
    def __init__(self, path=None):
        super().__init__(title=L("LMG App Installer", "نصب‌کننده‌ی برنامه LMG")); self.set_default_size(620, 520); self.set_icon_name("lmg-packages")
        self.path, self.busy = None, False
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for m in ("start", "end", "top", "bottom"): getattr(root, "set_margin_" + m)(18)
        self.add(root)
        root.pack_start(heading(L("LMG App Installer", "نصب‌کننده‌ی برنامه LMG"),
                                L("Install a program from a file: .deb, AppImage, .run, .sh, Flatpak, .tar.gz, .zip", "نصب برنامه از روی فایل: ‎.deb، AppImage، ‎.run، ‎.sh، Flatpak، ‎.tar.gz، ‎.zip")), False, False, 0)
        self.drop = Gtk.Button(); self.drop.get_style_context().add_class("lmg-card"); self.drop.set_size_request(-1, 130)
        self.drop_l = Gtk.Label(label=L("Click here to choose a file\nor drop it on this window", "برای انتخاب فایل اینجا کلیک کنید\nیا فایل را روی این پنجره بیندازید"), justify=Gtk.Justification.CENTER)
        self.drop.add(self.drop_l); self.drop.connect("clicked", self.choose); root.pack_start(self.drop, False, False, 0)
        self.info = Gtk.Label(xalign=0, wrap=True, selectable=True); root.pack_start(self.info, False, False, 0)
        self.log = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        sw = Gtk.ScrolledWindow(); sw.add(self.log); sw.set_min_content_height(120); root.pack_start(sw, True, True, 0)
        self.bar = Gtk.ProgressBar(); root.pack_start(self.bar, False, False, 0)
        row = Gtk.Box(spacing=10); root.pack_start(row, False, False, 0)
        self.status = Gtk.Label(xalign=0); row.pack_start(self.status, True, True, 0)
        self.btn = Gtk.Button(label=L("Install", "نصب")); self.btn.get_style_context().add_class("suggested-action"); self.btn.set_sensitive(False)
        self.btn.connect("clicked", self.go); row.pack_end(self.btn, False, False, 0)
        self.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("text/uri-list", 0, 1)], Gdk.DragAction.COPY)
        self.connect("drag-data-received", lambda w, c, x, y, sel, i, t: self.set_file(Gio.File.new_for_uri((sel.get_uris() or [""])[0]).get_path()))
        scrollable_window(self)
        self.show_all()
        if path: self.set_file(path)

    def say(self, s): self.status.set_text(s)
    def out(self, line):
        b = self.log.get_buffer(); b.insert(b.get_end_iter(), line + "\n"); self.log.scroll_to_mark(b.get_insert(), 0, False, 0, 0)
        self.bar.pulse()

    def choose(self, *_):
        d = Gtk.FileChooserDialog(title=L("Choose an app file", "انتخاب فایل برنامه"), transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons(L("Cancel", "لغو"), Gtk.ResponseType.CANCEL, L("Open", "باز کردن"), Gtk.ResponseType.OK)
        f = Gtk.FileFilter(); f.set_name(L("App files", "فایل‌های برنامه"))
        for p in ("*.deb", "*.AppImage", "*.appimage", "*.run", "*.sh", "*.bin", "*.flatpakref", "*.flatpak", "*.tar.gz", "*.tgz", "*.tar.xz", "*.tar.bz2", "*.tar.zst", "*.zip"): f.add_pattern(p)
        d.add_filter(f); a = Gtk.FileFilter(); a.set_name(L("All files", "همه‌ی فایل‌ها")); a.add_pattern("*"); d.add_filter(a)
        if d.run() == Gtk.ResponseType.OK: self.set_file(d.get_filename())
        d.destroy()

    NOTE = {"deb": ("Installs the package and the libraries it needs (asks for the administrator password).", "بسته و کتابخانه‌های لازمش را نصب می‌کند (رمز مدیر می‌خواهد)."),
            "appimage": ("Copies it to your Applications folder and adds it to the Start menu.", "آن را در پوشه‌ی Applications می‌گذارد و به منوی استارت اضافه می‌کند."),
            "flatpak": ("Installs the Flatpak app for your user.", "برنامه‌ی Flatpak را برای کاربر شما نصب می‌کند."),
            "script": ("Runs the installer program as administrator in a terminal window. Only do this with files you trust.", "برنامه‌ی نصب را با دسترسی مدیر در یک ترمینال اجرا می‌کند. فقط برای فایل‌های مورد اعتماد."),
            "archive": ("Unpacks it into your Applications folder and adds the program to the Start menu.", "آن را در پوشه‌ی Applications باز می‌کند و برنامه را به منوی استارت اضافه می‌کند.")}
    BAD = {"rpm": ("RPM packages are for other Linux systems (Fedora, openSUSE) and cannot be installed on LMG OS. Look for a .deb, AppImage or Flatpak of the same app.", "بسته‌های RPM برای لینوکس‌های دیگر (Fedora، openSUSE) هستند و روی LMG OS نصب نمی‌شوند. نسخه‌ی .deb، AppImage یا Flatpak همان برنامه را پیدا کنید."),
           "snap": ("Snap packages are not supported on LMG OS. Look for a .deb, AppImage or Flatpak.", "بسته‌های Snap در LMG OS پشتیبانی نمی‌شوند. نسخه‌ی .deb، AppImage یا Flatpak را پیدا کنید."),
           "windows": ("This is a Windows file. Double-click it in the file manager and LMG OS runs it with Wine.", "این فایل ویندوز است. در فایل‌منیجر روی آن دوبار کلیک کنید تا LMG OS با Wine اجرایش کند.")}

    def set_file(self, path):
        if not path or self.busy: return
        k = A.kind(path); self.path, self.k = path, k
        self.drop_l.set_text(os.path.basename(path))
        self.log.get_buffer().set_text(""); self.bar.set_fraction(0)
        if k in self.BAD: self.info.set_text(L(*self.BAD[k])); self.btn.set_sensitive(False); self.say(""); return
        if k is None: self.info.set_text(L("This file type is not an app installer I know.", "این نوع فایل، فایل نصب برنامه‌ای که بشناسم نیست.")); self.btn.set_sensitive(False); return
        try: sz = human(os.path.getsize(path))
        except OSError: sz = "?"
        self.info.set_text("%s  (%s)\n%s" % (A.nice_name(path), sz, L(*self.NOTE[k]))); self.btn.set_sensitive(True); self.say(L("Ready", "آماده"))

    def done(self, ok, msg=None):
        self.busy = False; self.bar.set_fraction(1 if ok else 0); self.btn.set_sensitive(True)
        self.say(msg or (L("Installed.", "نصب شد.") if ok else L("Installation failed. See the log above.", "نصب انجام نشد. گزارش بالا را ببینید.")))
        if ok: play_sound("success")

    def go(self, *_):
        if self.busy or not self.path: return
        k, p = self.k, self.path
        if k == "script" and not confirm(self, L("Run this installer as administrator?", "این برنامه‌ی نصب با دسترسی مدیر اجرا شود؟"), os.path.basename(p)): return
        self.busy = True; self.btn.set_sensitive(False); self.say(L("Working...", "در حال کار..."))
        try:
            if k == "deb": stream_cmd(admin_cmd("deb-install", p), self.out, lambda rc: self.done(rc == 0))
            elif k == "flatpak": stream_cmd(A.flatpak_cmd(p), self.out, lambda rc: self.done(rc == 0))
            elif k == "appimage":
                entry, dst = A.install_appimage(p); self.out(L("Copied to ", "کپی شد در ") + dst); self.done(True)
            elif k == "archive":
                def work():
                    try:
                        entry, root, main = A.install_archive(p)
                        GLib.idle_add(self.out, L("Unpacked into ", "باز شد در ") + root)
                        GLib.idle_add(self.done, True, None if entry else L("Unpacked, but no program to start was found. Open the folder to see the files.", "باز شد، اما برنامه‌ی قابل اجرا پیدا نشد. پوشه را باز کنید و فایل‌ها را ببینید."))
                    except Exception as e:
                        GLib.idle_add(self.out, str(e)); GLib.idle_add(self.done, False)
                threading.Thread(target=work, daemon=True).start()
            elif k == "script":
                run = [p] if os.access(p, os.X_OK) and not p.endswith((".sh", ".run")) else ["sh", p]
                env = ["env", "DISPLAY=" + os.environ.get("DISPLAY", ":0"), "XAUTHORITY=" + os.environ.get("XAUTHORITY", os.path.expanduser("~/.Xauthority"))]
                spawn(["xfce4-terminal", "--hold", "--title", "LMG App Installer", "-x", "pkexec"] + env + run)
                self.out(L("The installer runs in the terminal window.", "برنامه‌ی نصب در پنجره‌ی ترمینال اجرا می‌شود.")); self.done(True, L("Started in a terminal.", "در ترمینال شروع شد."))
        except Exception as e:
            self.out(str(e)); self.done(False)

def main():
    s = load_settings(); init_i18n(s); load_css()
    w = Win(sys.argv[1] if len(sys.argv) > 1 and os.path.exists(sys.argv[1]) else None); w.connect("destroy", Gtk.main_quit); Gtk.main()

if __name__ == "__main__":
    main()
