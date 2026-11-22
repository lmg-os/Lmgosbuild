import time
from lmgcommon import *
from settings_more import L, row, group, note
import recovery_lib as RC

class Page(PageBase):
    def __init__(self, win=None):
        super().__init__(win)
        self.box.pack_start(heading(L("Repair", "ترمیم"), L("If LMG OS cannot start, a healthy copy of the system on your disk can repair it. Your files stay.",
                                                           "اگر LMG OS روشن نشد، یک کپی سالم از سیستم روی دیسکت می‌تواند آن را ترمیم کند. فایل‌هایت می‌مانند.")), False, False, 0)
        self.state = note(""); self.bar = Gtk.ProgressBar(show_text=True); self.msg = note("")
        self.b_up = Gtk.Button(label=L("Update the repair copy", "به‌روزرسانی کپی ترمیم")); self.b_up.connect("clicked", self.refresh_image)
        self.b_go = Gtk.Button(label=L("Restart into LMG Repair", "راه‌اندازی در حالت ترمیم LMG")); self.b_go.get_style_context().add_class("suggested-action"); self.b_go.connect("clicked", self.go_repair)
        self.box.pack_start(group(L("Repair copy", "کپی ترمیم"), self.state,
                                  note(L("Created at install time and renewed with every upgrade. Needs about 2 GB of disk space.", "هنگام نصب ساخته می‌شود و با هر ارتقا نو می‌شود. حدود ۲ گیگابایت جا می‌خواهد.")),
                                  self.bar, self.msg, self.b_up), False, False, 0)
        self.box.pack_start(group(L("Repair now", "ترمیم همین حالا"),
                                  note(L("The computer restarts into the repair screen: repair system files, restore a backup, open a terminal, or fix the boot loader. "
                                         "You can also pick \"LMG OS Repair Options\" in the boot menu yourself, and it opens by itself after two failed starts.",
                                         "کامپیوتر در صفحهٔ ترمیم راه‌اندازی می‌شود: ترمیم فایل‌های سیستم، بازیابی بک‌آپ، ترمینال یا ترمیم بوت‌لودر. "
                                         "از منوی بوت هم می‌توانی «LMG OS Repair Options» را خودت بزنی، و بعد از دو بار روشن نشدن خودش باز می‌شود.")), self.b_go), False, False, 0)
        self.update()

    def update(self):
        st = RC.status("/")
        if st.get("present"):
            self.state.set_text(L("Ready: version %s, %s, made %s", "آماده: نسخهٔ %s، %s، ساخته‌شده در %s") % (st["version"] or "?", human(st["size"]), time.strftime("%Y-%m-%d", time.localtime(st["date"]))))
        else: self.state.set_text(L("No repair copy yet. Press \"Update the repair copy\" (downloads about 2 GB).", "هنوز کپی ترمیم نیست. «به‌روزرسانی کپی ترمیم» را بزن (حدود ۲ گیگابایت دانلود می‌شود)."))
        self.b_go.set_sensitive(bool(st.get("present")))

    def refresh_image(self, *_):
        self.b_up.set_sensitive(False); self.msg.set_text(L("Working...", "در حال کار..."))
        def line(l):
            if l.startswith("PCT "):
                p = l.split(" ", 2); self.bar.set_fraction(int(p[1]) / 100.0); self.bar.set_text("%s%%" % p[1])
            elif l.startswith("FAIL"): self.msg.set_text(l[5:])
            return False
        def done(rc):
            self.b_up.set_sensitive(True); self.update()
            if rc == 0: self.msg.set_text(L("Done.", "انجام شد."))
        stream_cmd(admin_cmd("recovery-refresh"), line, done)

    def go_repair(self, *_):
        if confirm(self.get_toplevel(), L("Restart into LMG Repair now?", "الان در حالت ترمیم LMG راه‌اندازی شود؟"), L("Save your work first.", "اول کارهایت را ذخیره کن.")):
            spawn(admin_cmd("repair-reboot"))
