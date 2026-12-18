"""Minesword Services toolbox: 38 small everyday tools in 7 groups (space, network, disks, system info, privacy, files, repair).
Each tool is one row: what it does, a Run button, the result goes to the log below. Tools that need root go through lmg-helper (pkexec)
with fixed commands; nothing here deletes anything without saying so first."""
import hashlib, os, re, secrets, shutil, string, subprocess, time
from lmgcommon import *
from modules.settings_more import L

HOME = os.path.expanduser("~")

def _out(cmd, timeout=30):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return (r.stdout + r.stderr).strip() or "(no output)"
    except FileNotFoundError: return L("This tool is not installed: ", "این ابزار نصب نیست: ") + cmd[0]
    except Exception as e: return str(e)

def _h(n):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB": return "%.1f %s" % (n, u)
        n /= 1024.0

def _dirsize(p):
    tot = 0
    for dp, _d, fs in os.walk(p, onerror=lambda e: None):
        for f in fs:
            try: tot += os.lstat(os.path.join(dp, f)).st_size
            except OSError: pass
    return tot

def _wipe(path):
    n = _dirsize(path) if os.path.isdir(path) else 0
    if os.path.isdir(path):
        for e in os.listdir(path):
            q = os.path.join(path, e)
            try: shutil.rmtree(q) if os.path.isdir(q) and not os.path.islink(q) else os.remove(q)
            except OSError: pass
    return n

# ---------- tools that return text ----------
def t_thumbs(): return L("Freed ", "آزاد شد: ") + _h(_wipe(HOME + "/.cache/thumbnails"))
def t_trash(): _out(["gio", "trash", "--empty"]); return L("Trash emptied.", "سطل زباله خالی شد.")
def t_browser_cache():
    tot = 0
    for p in (HOME + "/.cache/mozilla", HOME + "/.cache/chromium", HOME + "/.cache/google-chrome", HOME + "/.cache/BraveSoftware"):
        if os.path.isdir(p): tot += _wipe(p)
    return L("Browser caches cleared (passwords and bookmarks are untouched). Freed ", "کش مرورگرها پاک شد (رمزها و بوک‌مارک‌ها دست‌نخورده‌اند). آزاد شد: ") + _h(tot)
def t_flatpak_unused(): return _out(["flatpak", "uninstall", "--unused", "-y", "--user"], 300)
def t_recent():
    for f in (HOME + "/.local/share/recently-used.xbel",):
        try: open(f, "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<xbel version="1.0"></xbel>\n')
        except OSError: pass
    return L("Recent files list cleared.", "فهرست فایل‌های اخیر پاک شد.")
def t_old_downloads():
    d = HOME + "/Downloads"; lim = time.time() - 90 * 86400; rows = []
    for dp, _x, fs in os.walk(d):
        for f in fs:
            p = os.path.join(dp, f)
            try:
                st = os.stat(p)
                if st.st_mtime < lim: rows.append((st.st_size, p))
            except OSError: pass
    rows.sort(reverse=True)
    return "\n".join("%9s  %s" % (_h(s), p) for s, p in rows[:40]) or L("Nothing older than 3 months in Downloads.", "چیزی قدیمی‌تر از ۳ ماه در دانلودها نیست.")
def t_duplicates():
    by = {}
    for root in (HOME + "/Documents", HOME + "/Downloads", HOME + "/Pictures", HOME + "/Videos", HOME + "/Music"):
        for dp, _x, fs in os.walk(root):
            for f in fs:
                p = os.path.join(dp, f)
                try:
                    if not os.path.islink(p):
                        s = os.path.getsize(p)
                        if s > 1024: by.setdefault(s, []).append(p)
                except OSError: pass
    out = []; saved = 0
    for s, ps in sorted(by.items(), reverse=True):
        if len(ps) < 2: continue
        g = {}
        for p in ps:
            try: g.setdefault(hashlib.sha1(open(p, "rb").read(1 << 20)).hexdigest() + str(s), []).append(p)
            except OSError: pass
        for v in g.values():
            if len(v) > 1: out.append("%s each:\n   " % _h(s) + "\n   ".join(v)); saved += s * (len(v) - 1)
        if len(out) > 40: break
    return (L("Same-size files with the same start (check before deleting). Could free ~", "فایل‌های هم‌اندازه با شروع یکسان (پیش از حذف بررسی کنید). حدود ") + _h(saved) + "\n\n" + "\n".join(out)) if out else L("No duplicates found.", "فایل تکراری پیدا نشد.")
def t_ips():
    return _out(["ip", "-br", "address"]) + "\n\n" + L("Default route:\n", "مسیر پیش‌فرض:\n") + _out(["ip", "route", "show", "default"])
def t_ping():
    a = _out(["ping", "-c", "3", "-W", "2", "1.1.1.1"], 15).splitlines()[-2:]
    dns = _out(["getent", "hosts", "debian.org"], 10)
    return "\n".join(a) + "\n\nDNS: " + dns
def t_ports(): return _out(["ss", "-tuln"])
def t_wifi_list(): return _out(["nmcli", "-f", "SSID,SIGNAL,SECURITY,CHAN", "device", "wifi", "list"], 20)
def t_hosts(): return open("/etc/hosts").read()
def t_connections(): return _out(["ss", "-tunp", "state", "established"])
def t_disks(): return _out(["lsblk", "-o", "NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT,LABEL"]) + "\n\n" + _out(["df", "-hT", "-x", "tmpfs", "-x", "devtmpfs", "-x", "squashfs"])
def t_usb(): return _out(["lsusb"])
def t_inodes(): return _out(["df", "-i", "-x", "tmpfs", "-x", "devtmpfs"])
def t_hardware():
    parts = [("CPU", ["lscpu"]), ("Memory", ["free", "-h"]), ("PCI", ["lspci"]), ("USB", ["lsusb"])]
    return "\n\n".join("== %s ==\n%s" % (n, _out(c)) for n, c in parts)
def t_battery():
    for d in sorted(os.listdir("/sys/class/power_supply")) if os.path.isdir("/sys/class/power_supply") else []:
        if d.startswith("BAT"): return _out(["upower", "-i", "/org/freedesktop/UPower/devices/battery_" + d])
    return L("No battery found (desktop computer).", "باتری پیدا نشد (کامپیوتر رومیزی).")
def t_temps():
    if shutil.which("sensors"): return _out(["sensors"])
    rows = []
    try:
        for z in sorted(os.listdir("/sys/class/thermal")):
            if z.startswith("thermal_zone"):
                rows.append("%s: %.1f °C" % (open("/sys/class/thermal/%s/type" % z).read().strip(), int(open("/sys/class/thermal/%s/temp" % z).read()) / 1000.0))
    except Exception: pass
    return "\n".join(rows) or L("No temperature sensors found.", "حسگر دما پیدا نشد.")
def t_boot_time(): return _out(["systemd-analyze"]) + "\n\n" + "\n".join(_out(["systemd-analyze", "blame"]).splitlines()[:12])
def t_pkgcount():
    n = len([1 for l in _out(["dpkg-query", "-W", "-f", "${Status}\\n"]).splitlines() if l.endswith("installed")])
    last = _out(["sh", "-c", "grep ' install \\| upgrade ' /var/log/dpkg.log 2>/dev/null | tail -8"])
    return L("Installed packages: ", "بسته‌های نصب‌شده: ") + str(n) + "\n\n" + L("Latest changes:\n", "آخرین تغییرها:\n") + last
def t_who(): return _out(["who"]) + "\n\n" + _out(["last", "-n", "10"])
def t_password():
    pw = "".join(secrets.choice(string.ascii_letters + string.digits + "!@#$%^&*-_") for _ in range(20))
    try: subprocess.run(["xsel", "-bi"], input=pw, text=True, timeout=3)
    except Exception: pass
    return pw + "\n\n" + L("(copied to the clipboard if possible)", "(در صورت امکان در کلیپ‌بورد کپی شد)")
def t_clear_clip():
    for c in (["xsel", "-bc"], ["xsel", "-pc"]): _out(c)
    return L("Clipboard cleared.", "کلیپ‌بورد پاک شد.")
def t_restart_audio(): return _out(["systemctl", "--user", "restart", "pipewire", "pipewire-pulse", "wireplumber"]) + "\n" + L("Audio restarted.", "صدا دوباره راه‌اندازی شد.")
def t_restart_panel(): subprocess.Popen(["xfce4-panel", "-r"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return L("Taskbar restarted.", "نوار وظیفه دوباره راه‌اندازی شد.")
def t_restart_notify(): _out(["pkill", "-f", "lmg-notifyd"]); return L("Notifications restarted (they start again when needed).", "اعلان‌ها دوباره راه‌اندازی شدند.")
def t_df_home(): return _out(["du", "-h", "-d", "1", HOME], 120).replace(HOME, "~")

# ---------- tools that take a file / folder ----------
def f_hash(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest() + "  " + os.path.basename(p)
def f_shred(p): return _out(["shred", "-u", "-z", "-n", "1", p]) + "\n" + L("File destroyed.", "فایل نابود شد.")
def f_zip(p):
    base = p.rstrip("/"); return _out(["sh", "-c", "cd \"$(dirname \"$1\")\" && zip -rq \"$1.zip\" \"$(basename \"$1\")\" && echo \"$1.zip\"", "x", base], 300)
def f_unpack(p): return _out(["sh", "-c", "d=\"${1%.*}\"; [ -e \"$d\" ] && d=\"$d-unpacked\"; mkdir -p \"$d\" && (7z x -y -o\"$d\" \"$1\" >/dev/null 2>&1 || tar -xf \"$1\" -C \"$d\" 2>&1 || unzip -oq \"$1\" -d \"$d\") && echo \"$d\"", "x", p], 300)
def f_img_png(p): out = os.path.splitext(p)[0] + ".png"; return _out(["convert", p, out]) + "\n" + out
def f_img_jpg(p): out = os.path.splitext(p)[0] + ".jpg"; return _out(["convert", p, "-quality", "88", out]) + "\n" + out
def f_img_small(p): out = os.path.splitext(p)[0] + "-small.jpg"; return _out(["convert", p, "-resize", "1280x1280>", "-quality", "80", out]) + "\n" + out
def f_strip_meta(p): out = os.path.splitext(p)[0] + "-clean" + os.path.splitext(p)[1]; return _out(["convert", p, "-strip", out]) + "\n" + out
def f_size_of(p): return _h(_dirsize(p) if os.path.isdir(p) else os.path.getsize(p)) + "  " + p
def f_perm(p): return _out(["ls", "-la", p])
def f_find(p):
    return _out(["sh", "-c", "find \"$1\" -type f -size +100M -printf '%s %p\\n' 2>/dev/null | sort -rn | head -30", "x", p], 120)
def f_open_terminal(p): subprocess.Popen(["xfce4-terminal", "--working-directory", p if os.path.isdir(p) else os.path.dirname(p)]); return L("Terminal opened.", "ترمینال باز شد.")

# (title en, title fa, description en, description fa, kind, payload, chooser)   kind: py / admin / file
GROUPS = [
 ("svc_t_space", "user-trash-symbolic", L("Space and cleaning", "فضا و پاکسازی"), [
  ("Clear thumbnails", "پاک‌کردن پیش‌نمایش‌ها", "Small picture previews are made again when needed.", "پیش‌نمایش تصویرها در صورت نیاز دوباره ساخته می‌شود.", "py", t_thumbs, None),
  ("Empty the trash", "خالی‌کردن سطل زباله", "Deletes what is in the trash for good.", "محتوای سطل زباله برای همیشه پاک می‌شود.", "py", t_trash, None),
  ("Clear browser caches", "پاک‌کردن کش مرورگرها", "Firefox, Chromium, Chrome, Brave. Logins stay.", "فایرفاکس، کرومیوم، کروم، بریو. ورودها می‌مانند.", "py", t_browser_cache, None),
  ("Remove unused Flatpak runtimes", "حذف زیرساخت‌های بلااستفادهٔ فلتپک", "Frees space after uninstalling Flatpak apps.", "پس از حذف برنامه‌های فلتپک فضا آزاد می‌کند.", "py", t_flatpak_unused, None),
  ("Old files in Downloads", "فایل‌های قدیمی دانلودها", "Lists the biggest files older than 3 months (deletes nothing).", "بزرگ‌ترین فایل‌های قدیمی‌تر از ۳ ماه را فهرست می‌کند (چیزی حذف نمی‌شود).", "py", t_old_downloads, None),
  ("Find duplicate files", "یافتن فایل‌های تکراری", "Looks in Documents, Downloads, Pictures, Videos, Music (deletes nothing).", "در اسناد، دانلودها، تصویرها، ویدیوها و موسیقی می‌گردد (چیزی حذف نمی‌شود).", "py", t_duplicates, None)]),
 ("svc_t_net", "network-workgroup-symbolic", L("Network tools", "ابزارهای شبکه"), [
  ("My IP addresses", "آدرس‌های IP من", "Addresses of every connection and the gateway.", "آدرس هر اتصال و دروازه.", "py", t_ips, None),
  ("Connection test", "آزمایش اتصال", "Pings the internet and checks name lookup.", "اینترنت را پینگ می‌کند و جستجوی نام را می‌سنجد.", "py", t_ping, None),
  ("Nearby Wi-Fi networks", "شبکه‌های Wi-Fi اطراف", "Signal, security and channel of each one.", "قدرت، امنیت و کانال هر شبکه.", "py", t_wifi_list, None),
  ("Saved Wi-Fi passwords", "رمز Wi-Fi های ذخیره‌شده", "Shows the passwords of networks you joined before.", "رمز شبکه‌هایی که قبلاً وصل شده‌اید.", "admin", "svc-wifi-passwords", None),
  ("Open ports", "پورت‌های باز", "Programs that listen for connections on this computer.", "برنامه‌هایی که روی این کامپیوتر منتظر اتصال‌اند.", "py", t_ports, None),
  ("Active connections", "اتصال‌های فعال", "Who this computer is talking to right now.", "الان این کامپیوتر با چه کسی در ارتباط است.", "py", t_connections, None),
  ("Clear the DNS cache", "پاک‌کردن کش DNS", "Fixes sites that do not open after an address change.", "مشکل سایت‌هایی که پس از تغییر آدرس باز نمی‌شوند.", "admin", "svc-dns-flush", None),
  ("Restart the network", "راه‌اندازی دوبارهٔ شبکه", "Reconnects Wi-Fi and cable.", "Wi-Fi و کابل را دوباره وصل می‌کند.", "admin", "svc-net-restart", None)]),
 ("svc_t_disk", "drive-harddisk-symbolic", L("Disks and drives", "دیسک‌ها"), [
  ("Disks and partitions", "دیسک‌ها و پارتیشن‌ها", "Sizes, file systems, mount points and free space.", "اندازه، نوع سیستم‌فایل، محل اتصال و فضای خالی.", "py", t_disks, None),
  ("Speed up SSD (TRIM)", "تند‌کردن SSD (TRIM)", "Tells the SSD which blocks are free. Safe; do it once a week.", "به SSD می‌گوید کدام بلوک‌ها خالی است. بی‌خطر؛ هفته‌ای یک بار.", "admin", "svc-fstrim", None),
  ("Biggest files in a folder", "بزرگ‌ترین فایل‌های یک پوشه", "Pick a folder; files over 100 MB are listed.", "پوشه‌ای انتخاب کنید؛ فایل‌های بالای ۱۰۰ مگابایت فهرست می‌شود.", "file", f_find, "folder")]),
 ("svc_t_info", "computer-symbolic", L("System information", "اطلاعات سیستم"), [
  ("Hardware report", "گزارش سخت‌افزار", "CPU, memory, PCI and USB devices in one place.", "پردازنده، رم، PCI و USB در یک جا.", "py", t_hardware, None),
  ("Battery details", "جزئیات باتری", "Charge, wear and health of the battery.", "شارژ، فرسودگی و سلامت باتری.", "py", t_battery, None),
  ("Temperatures", "دمای قطعات", "Processor and other sensors.", "پردازنده و حسگرهای دیگر.", "py", t_temps, None),
  ("Why is boot slow?", "چرا بوت کند است؟", "Boot time and the 12 slowest services.", "زمان بوت و ۱۲ سرویس کندتر.", "py", t_boot_time, None),
  ("Packages and recent changes", "بسته‌ها و تغییرهای اخیر", "How many packages, what was installed lately.", "چند بسته نصب است و اخیراً چه نصب شده.", "py", t_pkgcount, None),
  ("Failed services", "سرویس‌های ناموفق", "Services that did not start.", "سرویس‌هایی که اجرا نشده‌اند.", "admin", "svc-failed-units", None),
  ("System errors since boot", "خطاهای سیستم از بوت", "The last 80 error lines of the system log.", "۸۰ خط آخر خطاهای گزارش سیستم.", "admin", "svc-journal-errors", None)]),
 ("svc_t_priv", "security-high-symbolic", L("Privacy and security", "حریم خصوصی و امنیت"), [
  ("Who is signed in", "چه کسی وارد شده", "Current sessions and the last 10 sign-ins.", "نشست‌های فعلی و ۱۰ ورود آخر.", "py", t_who, None),
  ("Strong password", "ساخت رمز قوی", "Makes a random 20-character password and copies it.", "رمز تصادفی ۲۰ نویسه می‌سازد و کپی می‌کند.", "py", t_password, None),
  ("Clear the clipboard", "پاک‌کردن کلیپ‌بورد", "Removes what you copied last.", "آخرین چیزی که کپی کرده‌اید را پاک می‌کند.", "py", t_clear_clip, None),
  ("File fingerprint (SHA-256)", "اثر انگشت فایل (SHA-256)", "Check a download is not damaged or changed.", "سالم‌بودن و تغییرنکردن یک دانلود را بسنجید.", "file", f_hash, "file"),
  ("Destroy a file for good", "نابودکردن کامل فایل", "Overwrites then deletes. It cannot be recovered!", "بازنویسی و حذف. بازیابی ممکن نیست!", "file", f_shred, "file-danger"),
  ("Remove photo location and camera data", "حذف مکان و اطلاعات دوربین عکس", "Saves a clean copy of a picture.", "یک نسخهٔ پاک‌شده از عکس ذخیره می‌کند.", "file", f_strip_meta, "file")]),
 ("svc_t_files", "folder-symbolic", L("Files and pictures", "فایل‌ها و تصویرها"), [
  ("Zip a folder or file", "فشرده‌کردن (zip)", "Makes name.zip next to it.", "کنار آن name.zip می‌سازد.", "file", f_zip, "any"),
  ("Unpack an archive", "بازکردن فایل فشرده", "zip, 7z, rar, tar... into a new folder.", "zip، 7z، rar، tar... در یک پوشهٔ تازه.", "file", f_unpack, "file"),
  ("Picture to PNG", "تبدیل تصویر به PNG", "A PNG copy next to the picture.", "یک نسخهٔ PNG کنار تصویر.", "file", f_img_png, "file"),
  ("Make a picture smaller", "کوچک‌کردن حجم تصویر", "Fits within 1280 px, ready to send.", "تا ۱۲۸۰ پیکسل، آمادهٔ ارسال.", "file", f_img_small, "file")]),
 ("svc_t_fix", "emblem-system-symbolic", L("Repair and restart", "تعمیر و راه‌اندازی دوباره"), [
  ("Fix broken packages", "تعمیر بسته‌های خراب", "Finishes interrupted installs and repairs dependencies.", "نصب‌های نیمه‌کاره را تمام و وابستگی‌ها را درست می‌کند.", "admin", "svc-fix-packages", None),
  ("Rebuild icon, font and app caches", "بازسازی کش آیکون، فونت و برنامه‌ها", "Fixes missing icons or menu entries.", "آیکون‌ها یا موارد گمشدهٔ منو را درست می‌کند.", "admin", "svc-icon-cache", None),
  ("Fix the date and time", "اصلاح تاریخ و ساعت", "Turns on automatic time from the internet and syncs now.", "ساعت خودکار از اینترنت را روشن و همین حالا همگام می‌کند.", "admin", "svc-time-sync", None),
  ("Restart sound", "راه‌اندازی دوبارهٔ صدا", "When the sound is gone or crackles.", "وقتی صدا قطع است یا خش‌خش دارد.", "py", t_restart_audio, None),
  ("Restart Bluetooth", "راه‌اندازی دوبارهٔ بلوتوث", "When a device will not connect.", "وقتی دستگاهی وصل نمی‌شود.", "admin", "svc-bt-restart", None),
  ("Restart the taskbar", "راه‌اندازی دوبارهٔ نوار وظیفه", "When the panel or its icons look wrong.", "وقتی نوار یا آیکون‌هایش درست نیستند.", "py", t_restart_panel, None)]),
]
NAMES = {k: n for k, _i, n, _r in GROUPS}
COUNT = sum(len(r) for _k, _i, _n, r in GROUPS)

def choose(parent, kind):
    folder = kind == "folder"
    dlg = Gtk.FileChooserNative(title=L("Choose", "انتخاب"), action=Gtk.FileChooserAction.SELECT_FOLDER if folder else Gtk.FileChooserAction.OPEN, transient_for=parent)
    if kind == "any":
        pass
    res = dlg.get_filename() if dlg.run() == Gtk.ResponseType.ACCEPT else None
    return res

class ToolboxPage(PageBase):
    def __init__(self, win, key, rows):
        super().__init__(win)
        name = NAMES[key]
        self.box.pack_start(heading(name, L("%d tools. Press Run; the result appears below." % len(rows), "%d ابزار. اجرا را بزنید؛ نتیجه پایین نمایش داده می‌شود." % len(rows))), False, False, 0)
        lst = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for en, fa, den, dfa, kind, payload, chooser in rows:
            h = Gtk.Box(spacing=12); left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t1 = Gtk.Label(label=L(en, fa), xalign=0, wrap=True, max_width_chars=48); left.pack_start(t1, False, False, 0)
            d = L(den, dfa)
            if d:
                s = Gtk.Label(label=d, xalign=0, wrap=True, max_width_chars=48); s.get_style_context().add_class("lmg-sub"); left.pack_start(s, False, False, 0)
            b = Gtk.Button(label=L("Run", "اجرا"), valign=Gtk.Align.CENTER)
            if chooser and chooser.endswith("danger"): b.get_style_context().add_class("destructive-action")
            b.connect("clicked", self.run_tool, en, kind, payload, chooser)
            h.pack_start(left, True, True, 0); h.pack_end(b, False, False, 0); lst.pack_start(h, False, False, 0)
        self.box.pack_start(card(lst), False, False, 0)
        self.log = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        ls = Gtk.ScrolledWindow(); ls.set_size_request(-1, 190); ls.add(self.log); self.box.pack_start(ls, True, True, 0)
        self.busy = False

    def say(self, text):
        b = self.log.get_buffer(); b.set_text(text) if text is not None else None

    def append(self, line):
        b = self.log.get_buffer(); b.insert(b.get_end_iter(), line + "\n"); self.log.scroll_mark_onscreen(b.get_insert())

    def run_tool(self, _b, title, kind, payload, chooser):
        if self.busy: return
        arg = None
        if chooser:
            arg = choose(self.get_toplevel(), chooser.split("-")[0])
            if not arg: return
            if chooser.endswith("danger") and not confirm(self.get_toplevel(), L("Destroy this file for good? It cannot be recovered.\n", "این فایل برای همیشه نابود شود؟ بازیابی ممکن نیست.\n") + arg): return
        self.busy = True; self.say(L("Working...", "در حال انجام...") + "\n")
        def done(text):
            self.busy = False; self.say(text); return False
        if kind == "admin":
            self.say(""); out = []
            def line(l): self.append(l)
            def fin(rc): self.busy = False; self.append(L("Done.", "انجام شد.") if rc == 0 else L("Failed", "ناموفق") + " (%s)" % rc)
            stream_cmd(admin_cmd(payload), line, fin)
            return
        def work():
            try: return payload(arg) if arg is not None else payload()
            except Exception as e: return L("Error: ", "خطا: ") + str(e)
        in_thread(work, done)

def make_pages():
    out = []
    for key, icon, _name, rows in GROUPS:
        out.append((key, icon, (lambda k, r: lambda win: ToolboxPage(win, k, r))(key, rows)))
    return out
