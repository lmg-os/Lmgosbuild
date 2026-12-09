import getpass, os, subprocess, threading
from lmgcommon import *
from settings_more import L
import accounts_lib as A


def acct_run(args, stdin, done):
    """pkexec lmg-helper acct ... ; the password goes through stdin (never on the command line). done(rc, message) runs on the GTK thread."""
    def work():
        try:
            p = subprocess.run(admin_cmd("acct", *args), input=(stdin or ""), capture_output=True, text=True, timeout=300)
            msg = (p.stdout or p.stderr or "").strip().splitlines()
            GLib.idle_add(done, p.returncode, msg[-1] if msg else "")
        except Exception as e: GLib.idle_add(done, 1, str(e))
    threading.Thread(target=work, daemon=True).start()


def ask(parent, title, fields, ok=None):
    """Small dialog: fields = [(label, secret, default)] -> list of texts, or None."""
    d = Gtk.Dialog(title=title, transient_for=parent, modal=True)
    d.add_button(L("Cancel", "انصراف"), Gtk.ResponseType.CANCEL); b = d.add_button(ok or L("OK", "تأیید"), Gtk.ResponseType.OK); b.get_style_context().add_class("suggested-action")
    g = Gtk.Grid(column_spacing=12, row_spacing=10, margin=18); ents = []
    for i, (lab, secret, dflt) in enumerate(fields):
        g.attach(Gtk.Label(label=lab, xalign=0), 0, i, 1, 1)
        e = Gtk.Entry(text=dflt or "", visibility=not secret, activates_default=True); e.set_width_chars(28); g.attach(e, 1, i, 1, 1); ents.append(e)
    d.get_content_area().add(g); d.set_default_response(Gtk.ResponseType.OK); d.show_all()
    r = d.run(); out = [e.get_text() for e in ents] if r == Gtk.ResponseType.OK else None; d.destroy(); return out


class Page(PageBase):
    def __init__(self, win=None):
        super().__init__(win)
        self.me = getpass.getuser(); self.sel = None
        self.box.pack_start(heading(t("accounts"), L("Create and manage the people who use this computer. Changes ask for an administrator password.",
                                                      "ساخت و مدیریت افرادی که از این رایانه استفاده می‌کنند. تغییرات رمز مدیر می‌خواهند.")), False, False, 0)
        top = Gtk.Box(spacing=8)
        b = Gtk.Button(label=L("＋ Add a user", "＋ افزودن کاربر")); b.get_style_context().add_class("suggested-action"); b.connect("clicked", self.add_user); top.pack_start(b, False, False, 0)
        self.msg = Gtk.Label(label="", xalign=0, wrap=True); self.msg.get_style_context().add_class("lmg-sub"); top.pack_start(self.msg, True, True, 8)
        self.box.pack_start(top, False, False, 0)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE); self.list.connect("row-selected", self.on_sel)
        self.box.pack_start(card(self.list), False, False, 0)
        self.det = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); self.box.pack_start(card(self.det), False, False, 0)
        self.refresh()

    def on_show(self): self.refresh()

    def say(self, s): self.msg.set_text(s)

    def refresh(self, keep=None):
        users = A.real_users(); adm = set(A.admins(users)); restr = A.load_restricted()
        try: locked = A.locked_users(open("/etc/shadow").read())
        except OSError: locked = set()               # a standard user cannot read it: the state shows after sign-in as administrator
        self.users = {u["name"]: dict(u, admin=u["name"] in adm, restricted=u["name"] in restr, locked=u["name"] in locked) for u in users}
        for c in self.list.get_children(): self.list.remove(c)
        for u in self.users.values():
            row = Gtk.ListBoxRow(); row.uname = u["name"]; h = Gtk.Box(spacing=12); h.set_border_width(8)
            av = Gtk.Label(label=(u["full"] or u["name"])[:1].upper()); av.get_style_context().add_class("lmg-title"); av.set_size_request(40, 40); h.pack_start(av, False, False, 0)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); n = Gtk.Label(label=(u["full"] or u["name"]) + ("   " + L("(you)", "(شما)") if u["name"] == self.me else ""), xalign=0); n.get_style_context().add_class("lmg-title")
            kind = L("Administrator", "مدیر") if u["admin"] else L("Standard user", "کاربر عادی")
            if u["locked"]: kind += " · " + L("disabled", "غیرفعال")
            if u["restricted"]: kind += " · " + L("no Control Panel", "بدون کنترل پنل")
            s = Gtk.Label(label="@%s  ·  %s" % (u["name"], kind), xalign=0); s.get_style_context().add_class("lmg-sub")
            v.pack_start(n, False, False, 0); v.pack_start(s, False, False, 0); h.pack_start(v, True, True, 0); row.add(h); self.list.add(row)
        self.list.show_all()
        want = keep or self.sel
        for r in self.list.get_children():
            if getattr(r, "uname", None) == want: self.list.select_row(r); break
        else: self.show_detail(None)

    def on_sel(self, lb, row):
        self.sel = getattr(row, "uname", None) if row else None; self.show_detail(self.sel)

    def show_detail(self, name):
        for c in self.det.get_children(): self.det.remove(c)
        if not name or name not in self.users:
            l = Gtk.Label(label=L("Pick an account to change it.", "برای تغییر، یک حساب را انتخاب کنید."), xalign=0); l.get_style_context().add_class("lmg-sub"); self.det.pack_start(l, False, False, 0); self.det.show_all(); return
        u = self.users[name]; me = name == self.me
        def btn(text, fn, danger=False):
            b = Gtk.Button(label=text); b.connect("clicked", lambda *_: fn(name)); (b.get_style_context().add_class("destructive-action") if danger else None); return b
        h = Gtk.Label(label=u["full"] or name, xalign=0); h.get_style_context().add_class("lmg-title"); self.det.pack_start(h, False, False, 0)
        row = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=4, column_spacing=8, row_spacing=8)
        row.add(btn(L("Change password", "تغییر رمز"), self.pw)); row.add(btn(L("Change name", "تغییر نام"), self.rename))
        row.add(btn(L("Make standard user", "تبدیل به کاربر عادی") if u["admin"] else L("Make administrator", "تبدیل به مدیر"), self.toggle_admin))
        if not me: row.add(btn(L("Enable account", "فعال‌سازی حساب") if u["locked"] else L("Disable account", "غیرفعال‌سازی حساب"), self.toggle_lock))
        if not me: row.add(btn(L("Delete account", "حذف حساب"), self.delete, True))
        self.det.pack_start(row, False, False, 0)
        if not u["admin"]:
            r = Gtk.Box(spacing=12); r.pack_start(Gtk.Label(label=L("Do not allow this user to open Control Panel", "اجازهٔ باز کردن کنترل پنل به این کاربر داده نشود"), xalign=0), True, True, 0)
            sw = Gtk.Switch(active=u["restricted"]); sw.connect("state-set", lambda s_, on: (self.restrict(name, on), False)[1]); r.pack_end(sw, False, False, 0); self.det.pack_start(r, False, False, 0)
        self.det.show_all()

    def _done(self, keep=None, ok_msg=""):
        def cb(rc, m):
            self.say(ok_msg if rc == 0 else (L("Not done: ", "انجام نشد: ") + m)); self.refresh(keep)
        return cb

    def add_user(self, *_):
        r = ask(self.get_toplevel(), L("New user", "کاربر جدید"), [(L("User name (small letters)", "نام کاربری (حروف کوچک انگلیسی)"), False, ""), (L("Full name", "نام کامل"), False, ""),
                                                                (L("Password", "رمز"), True, ""), (L("Repeat password", "تکرار رمز"), True, "")])
        if not r: return
        name, full, p1, p2 = [x.strip() if i < 2 else x for i, x in enumerate(r)]
        if p1 != p2: self.say(L("The two passwords are different.", "دو رمز یکی نیستند.")); return
        if not A.valid_username(name): self.say(L("The user name must start with a letter and use only small letters, digits, - and _.", "نام کاربری باید با حرف شروع شود و فقط حروف کوچک، عدد، - و _ داشته باشد.")); return
        adm = confirm(self.get_toplevel(), L("Make this user an administrator?", "این کاربر مدیر باشد؟"), L("Administrators can install programs and change the system. Choose No for a standard user.", "مدیر می‌تواند برنامه نصب کند و سیستم را تغییر دهد. برای کاربر عادی «خیر» را بزنید."))
        self.say(L("Creating…", "در حال ساخت…")); acct_run(["create", name, full or name, "admin" if adm else "standard"], p1 + "\n", self._done(name, L("User created.", "کاربر ساخته شد.")))

    def pw(self, name):
        r = ask(self.get_toplevel(), L("New password for ", "رمز جدید برای ") + name, [(L("Password", "رمز"), True, ""), (L("Repeat password", "تکرار رمز"), True, "")])
        if not r: return
        if r[0] != r[1]: self.say(L("The two passwords are different.", "دو رمز یکی نیستند.")); return
        acct_run(["passwd", name], r[0] + "\n", self._done(name, L("Password changed.", "رمز تغییر کرد.")))

    def rename(self, name):
        r = ask(self.get_toplevel(), L("Change name", "تغییر نام"), [(L("Full name", "نام کامل"), False, self.users[name]["full"])])
        if r: acct_run(["fullname", name, r[0].strip()], "", self._done(name, L("Name changed.", "نام تغییر کرد.")))

    def toggle_admin(self, name):
        on = not self.users[name]["admin"]
        acct_run(["admin", name, "on" if on else "off"], "", self._done(name, L("Account type changed. It applies at the next sign-in.", "نوع حساب تغییر کرد. با ورود بعدی اعمال می‌شود.")))

    def toggle_lock(self, name):
        on = not self.users[name]["locked"]
        acct_run(["lock", name, "on" if on else "off"], "", self._done(name, L("Done.", "انجام شد.")))

    def restrict(self, name, on):
        acct_run(["restrict", name, "on" if on else "off"], "", self._done(name, L("Saved.", "ذخیره شد.")))

    def delete(self, name):
        if not confirm(self.get_toplevel(), L("Delete the account %s?", "حساب %s حذف شود؟") % name, L("The user is signed out and the account is removed.", "کاربر خارج می‌شود و حساب حذف می‌شود.")): return
        keep = confirm(self.get_toplevel(), L("Keep this user's files?", "فایل‌های این کاربر نگه داشته شود؟"), L("Yes keeps the home folder; No deletes it with everything inside.", "«بله» پوشهٔ خانگی را نگه می‌دارد؛ «خیر» همه چیز را پاک می‌کند."))
        self.sel = None; acct_run(["delete", name, "keep" if keep else "remove"], "", self._done(None, L("Account deleted.", "حساب حذف شد.")))
