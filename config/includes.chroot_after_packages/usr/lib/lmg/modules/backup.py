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
        self.box.pack_start(note(L("To restore a backup: restart into LMG Repair (Repair page) and choose \"Restore a backup\".", "برای بازیابی بک‌آپ: وارد ترمیم LMG شو (صفحهٔ ترمیم) و «بازیابی بک‌آپ» را بزن.")), False, False, 0)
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
            self.lst.pack_start(Gtk.Label(label="%s   %s   %s" % (time.strftime("%Y-%m-%d %H:%M", time.localtime(b["date"])), human(os.path.getsize(b["path"])), b["path"]), xalign=0), False, False, 0)
        if not found: self.lst.pack_start(note(L("No backup yet.", "هنوز بک‌آپی نیست.")), False, False, 0)
        self.lst.show_all()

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
