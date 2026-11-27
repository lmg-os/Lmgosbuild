import os, time
from lmgcommon import *
from settings_more import L, row, group, note
import backup_lib as B

class Page(PageBase):
    def __init__(self, win=None):
        super().__init__(win)
        self.dest = None
        self.box.pack_start(heading(L("Backup", "بک‌آپ"), L("Save your files and settings. If LMG OS ever cannot start, LMG Repair can put them back.",
                                                           "فایل‌ها و تنظیماتت را ذخیره کن. اگر LMG OS روشن نشد، ترمیم LMG می‌تواند آن‌ها را برگرداند.")), False, False, 0)
        self.combo = Gtk.ComboBoxText(); self.fill_dest()
        pick = Gtk.Button(label=L("Choose folder...", "انتخاب پوشه...")); pick.connect("clicked", self.pick_folder)
        h = Gtk.Box(spacing=6); h.pack_start(self.combo, True, True, 0); h.pack_start(pick, False, False, 0)
        self.bar = Gtk.ProgressBar(show_text=True); self.st = note("")
        self.go = Gtk.Button(label=L("Back up now", "الان بک‌آپ بگیر")); self.go.get_style_context().add_class("suggested-action"); self.go.connect("clicked", self.start)
        self.box.pack_start(group(L("Make a backup", "گرفتن بک‌آپ"),
                                  note(L("An external drive or USB stick is the safest place. Your whole home folder is saved (without caches and the trash).",
                                         "درایو خارجی یا فلش امن‌ترین جاست. کل پوشهٔ خانه ذخیره می‌شود (بدون حافظهٔ موقت و سطل زباله).")),
                                  row(L("Save to", "ذخیره در"), h), self.bar, self.st, self.go), False, False, 0)
        self.lst = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.box.pack_start(group(L("Backups found", "بک‌آپ‌های موجود"), self.lst), False, False, 0)
        self.rbar = Gtk.ProgressBar(show_text=True); self.rst = note("")
        self.box.pack_start(note(L("Restore puts the files of your own home folder back (files with the same name are replaced, other files stay). If LMG OS cannot start at all, use LMG Repair from the boot menu instead.",
                                   "بازیابی فایل‌های پوشهٔ خانهٔ خودت را برمی‌گرداند (فایل هم‌نام جایگزین می‌شود، بقیه می‌مانند). اگر LMG OS اصلاً روشن نمی‌شود از منوی بوت، ترمیم LMG را بزن.")), False, False, 0)
        self.box.pack_start(self.rbar, False, False, 0); self.box.pack_start(self.rst, False, False, 0)
        self.refresh_list()

    def fill_dest(self):
        self.combo.remove_all()
        for mp, label, size in B.destinations(): self.combo.append(mp, "%s (%s)  -  %s" % (label, size, mp))
        home = os.path.expanduser("~/Backups"); self.combo.append(home, L("This computer", "همین کامپیوتر") + "  -  " + home)
        self.combo.set_active(0)

    def pick_folder(self, *_):
        d = Gtk.FileChooserDialog(title=L("Choose a folder", "یک پوشه انتخاب کن"), parent=self.get_toplevel(), action=Gtk.FileChooserAction.SELECT_FOLDER)
        d.add_buttons(L("Cancel", "لغو"), Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
        if d.run() == Gtk.ResponseType.OK:
            p = d.get_filename(); self.combo.append(p, p); self.combo.set_active_id(p)
        d.destroy()

    def refresh_list(self):
        for c in self.lst.get_children(): self.lst.remove(c)
        dirs = [m for m, _l, _s in B.destinations()] + [os.path.expanduser("~/Backups")]
        found = B.find_backups(dirs)
        for b in found[:12]:
            lab = Gtk.Label(label="%s   %s   %s" % (time.strftime("%Y-%m-%d %H:%M", time.localtime(b["date"])), human(os.path.getsize(b["path"])), b["path"]), xalign=0)
            lab.set_ellipsize(3); lab.set_hexpand(True)
            rb = Gtk.Button(label=L("Restore", "بازیابی")); rb.connect("clicked", lambda _b, p=b["path"]: self.restore(p))
            h = Gtk.Box(spacing=8); h.pack_start(lab, True, True, 0); h.pack_start(rb, False, False, 0)
            self.lst.pack_start(h, False, False, 0)
        other = Gtk.Button(label=L("Restore from another file...", "بازیابی از فایل دیگر...")); other.connect("clicked", self.restore_other)
        self.lst.pack_start(other, False, False, 0)
        if not found: self.lst.pack_start(note(L("No backup yet.", "هنوز بک‌آپی نیست.")), False, False, 0)
        self.lst.show_all()

    def restore_other(self, *_):
        d = Gtk.FileChooserDialog(title=L("Choose a backup file", "یک فایل بک‌آپ انتخاب کن"), parent=self.get_toplevel(), action=Gtk.FileChooserAction.OPEN)
        d.add_buttons(L("Cancel", "لغو"), Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
        flt = Gtk.FileFilter(); flt.set_name("lmg-backup-*.tar.gz"); flt.add_pattern("*.tar.gz"); d.add_filter(flt)
        p = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        if p: self.restore(p)

    def restore(self, path):
        meta = B.read_meta(path)
        if not meta: self.rst.set_text(L("This is not an LMG backup.", "این فایل بک‌آپ LMG نیست.")); return
        dlg = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
                                text=L("Restore this backup?", "این بک‌آپ بازیابی شود؟"))
        dlg.format_secondary_text(L("Files with the same name in your home folder are replaced by the saved ones.\n", "فایل‌های هم‌نام در پوشهٔ خانه با نسخهٔ ذخیره‌شده جایگزین می‌شوند.\n") + path)
        ok = dlg.run() == Gtk.ResponseType.YES; dlg.destroy()
        if not ok: return
        me = os.path.basename(os.path.expanduser("~").rstrip("/"))
        self.rst.set_text(L("Restoring...", "در حال بازیابی...")); self.rbar.set_fraction(0)
        def prog(p, text): GLib.idle_add(lambda: (self.rbar.set_fraction(p / 100.0), self.rbar.set_text("%d%%" % p), False)[2])
        def work(): return B.restore(path, "/", prog, homes=[me])
        def done(r):
            ok2, info = (False, str(r)) if isinstance(r, Exception) else r
            self.rst.set_text((L("Done. Files restored: ", "انجام شد. فایل‌های بازیابی‌شده: ") + str(info)) if ok2 else (L("It did not work: ", "انجام نشد: ") + str(info)))
        in_thread(work, done)

    def start(self, *_):
        dest = self.combo.get_active_id()
        if not dest: return
        self.go.set_sensitive(False); self.bar.set_fraction(0); self.st.set_text(L("Saving...", "در حال ذخیره..."))
        homes = [os.path.expanduser("~")]
        def prog(p, text): GLib.idle_add(lambda: (self.bar.set_fraction(p / 100.0), self.bar.set_text("%d%%" % p), False)[2])
        def work(): return B.create(dest, homes, prog, extra={"kind": "user"})
        def done(r):
            self.go.set_sensitive(True)
            ok, info = (False, str(r)) if isinstance(r, Exception) else r
            self.st.set_text((L("Saved: ", "ذخیره شد: ") + info) if ok else (L("It did not work: ", "انجام نشد: ") + info)); self.refresh_list()
        in_thread(work, done)
