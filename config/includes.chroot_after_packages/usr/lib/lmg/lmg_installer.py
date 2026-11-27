#!/usr/bin/python3
"""LMG OS installer front door (live session, runs as root).
Looks for an older LMG OS already installed on this computer. If there is one it offers to UPGRADE it (only the system is
replaced; files, accounts and programs stay), otherwise - or when the user chooses so - it starts the normal installer (Calamares)."""
import http.server, json, os, signal, subprocess, sys, threading, time
sys.path.insert(0, "/usr/lib/lmg")
from lmgcommon import *
import lmgupgrade as G

PROBE = "/run/lmg/probe"
TARGET = "/run/lmg/target"
FS_OK = ("ext4", "ext3", "ext2", "btrfs", "xfs", "f2fs")


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def list_partitions():
    r = sh(["lsblk", "-J", "-p", "-o", "NAME,FSTYPE,TYPE,SIZE,LABEL,MOUNTPOINT"])
    out = []
    def walk(nodes):
        for n in nodes or []:
            out.append(n); walk(n.get("children"))
    try: walk(json.loads(r.stdout).get("blockdevices"))
    except Exception: pass
    return out


def unlock_luks(passphrase):
    """Open every LUKS partition that accepts this passphrase (the user usually has the same one everywhere)."""
    opened = []
    for p in list_partitions():
        if p.get("fstype") == "crypto_LUKS":
            name = "lmgprobe_" + os.path.basename(p["name"])
            r = subprocess.run(["cryptsetup", "open", p["name"], name, "--key-file", "-"], input=passphrase, text=True, capture_output=True)
            if r.returncode == 0: opened.append(name)
    sh(["vgchange", "-ay"])
    return opened


def find_installs():
    """[{dev, version, host, size}] for every partition holding an LMG OS."""
    sh(["vgchange", "-ay"])
    found = []
    for p in list_partitions():
        dev, fs = p.get("name"), p.get("fstype")
        if fs not in FS_OK or p.get("type") == "loop" or p.get("mountpoint") == "/":
            continue
        already = p.get("mountpoint")
        mp = already or (PROBE + "/" + os.path.basename(dev))
        if not already:
            os.makedirs(mp, exist_ok=True)
            if sh(["mount", "-o", "ro", dev, mp]).returncode != 0:
                continue
        try:
            if G.is_lmg_root(mp):
                try: host = open(mp + "/etc/hostname").read().strip()
                except Exception: host = ""
                found.append({"dev": dev, "version": G.current_version(mp) or "1.0", "host": host, "size": p.get("size", "")})
        finally:
            if not already:
                sh(["umount", "-l", mp])
    return found


def mount_target(dev):
    """Mount the installed system read-write plus the partitions its fstab needs for booting (/boot, /boot/efi...)."""
    os.makedirs(TARGET, exist_ok=True)
    sh(["umount", dev])          # the file manager may have opened it (read-only) in the live session
    r = sh(["mount", dev, TARGET])
    if r.returncode != 0: raise RuntimeError("Could not open the installed system: " + r.stderr.strip())
    mounted = [TARGET]
    try:
        lines = open(TARGET + "/etc/fstab").read().splitlines()
    except Exception:
        lines = []
    for l in lines:
        f = l.split()
        if len(f) < 3 or l.lstrip().startswith("#") or f[1] in ("/", "none", "swap") or f[2] in ("swap", "tmpfs", "nfs", "cifs"):
            continue
        if not f[1].startswith(("/boot", "/usr", "/var", "/opt", "/etc")) or "/home" in f[1]:
            continue
        spec = sh(["findfs", f[0]]).stdout.strip() if "=" in f[0] else f[0]
        if not spec: continue
        mp = TARGET + f[1]; os.makedirs(mp, exist_ok=True)
        if sh(["mount", spec, mp]).returncode == 0: mounted.append(mp)
    for b in ("dev", "proc", "sys", "run"):
        os.makedirs(TARGET + "/" + b, exist_ok=True)
        if sh(["mount", "--rbind", "/" + b, TARGET + "/" + b]).returncode == 0:
            sh(["mount", "--make-rslave", TARGET + "/" + b])      # private copy: unmounting it later must NOT unmount the live /dev/pts, /proc... (that broke every terminal)
            mounted.append(TARGET + "/" + b)
    return mounted


def umount_target(mounted):
    sh(["sync"])
    for m in reversed(mounted):
        sh(["umount", "-R", "-l", m])


class Screen:
    """The full-screen upgrade animation (same page as the boot-time upgrade): local page server + WebKit viewer."""
    PORT = 8766

    def __init__(self):
        self.state = {"scene": "upgrade", "pct": 0, "lang": "fa" if current_language() == "fa" else "en"}
        self.proc = self.httpd = None

    def start(self):
        ui = self
        class H(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a, **k): super().__init__(*a, directory="/usr/share/lmg/update-ui", **k)
            def do_GET(self):
                if self.path.startswith("/status.json"):
                    b = json.dumps(ui.state).encode()
                    self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b); return
                super().do_GET()
            def log_message(self, *a): pass
        try:
            self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", self.PORT), H)
            threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
            self.proc = subprocess.Popen([sys.executable, "/usr/lib/lmg/update_view.py", "http://127.0.0.1:%d/upgrade.html" % self.PORT],
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except Exception as e:
            G.log("upgrade screen: %r" % e)

    def scene(self, name): self.state["scene"] = name
    def pct(self, p): self.state["pct"] = max(0, min(100, p))

    def stop(self):
        try:
            if self.proc and self.proc.poll() is None: os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
        except Exception: pass
        try:
            if self.httpd: self.httpd.shutdown()
        except Exception: pass


def run_upgrade(dev, progress):
    """The upgrade of the installed system on `dev` from this live image, with the full-screen animation. Returns (ok, message)."""
    src, srcm = G.live_source()
    if not src: return False, "The new system image was not found on this live medium."
    new_ver = G.current_version(src)
    mounted = []
    scr = Screen()
    def prog(p, text):
        scr.pct(p); progress(p, text)
    try:
        progress(1, "Opening the installed system")
        mounted = mount_target(dev)
        old_ver = G.current_version(TARGET)
        need = G.MIN_FREE            # the new system replaces files one by one: room for the biggest changes plus the new kernel files
        if G.free_bytes(TARGET) < need:
            return False, "Not enough free space on the installed system: about %d MB are needed, %d MB are free." % (need // 2**20, G.free_bytes(TARGET) // 2**20)
        scr.start()
        G.upgrade_tree(src, TARGET, lambda p, t: prog(2 + p * 0.6, t), backup_dir=TARGET + "/var/lib/lmg/upgrade-backup")
        prog(62, "Boot files")
        if not G.boot_files(TARGET, lambda p, t: prog(62 + p * 0.15, t)):
            scr.scene("error"); time.sleep(5)
            return False, "No kernel was found after the upgrade."
        try:                  # renew the healthy copy used by "LMG OS Repair Options"
            import recovery_lib as RC
            ok, msg = RC.store_from_live(TARGET, new_ver or "", lambda p, t: prog(77 + p * 0.2, "Repair copy"))
            G.log("recovery image: %s %s" % (ok, msg))
        except Exception as e:
            G.log("recovery image failed: %r" % (e,))
        prog(100, "")
        t0 = time.monotonic(); scr.scene("optimize")
        G.optimize(TARGET)                       # caches, TRIM on SSD / defragmentation on a hard disk
        G.write_marker(TARGET, old_ver, new_ver)
        queue_welcome(TARGET)
        G.write_json(TARGET + "/var/lib/lmg/update-result.json", {"kind": "upgrade", "ok": True, "message": "", "from": old_ver, "to": new_ver, "ts": int(time.time())})
        time.sleep(max(0, 12 - (time.monotonic() - t0)))
        scr.scene("restart"); time.sleep(5)
        return True, ""
    except Exception as e:
        G.log("installer upgrade failed: %r" % e)
        scr.scene("error"); time.sleep(4)
        return False, str(e)
    finally:
        scr.stop()
        umount_target(mounted)
        G.umount_all(srcm)


def queue_welcome(target):
    """After a flash upgrade every existing user gets the first-run welcome once (a fresh install gets it from /etc/skel)."""
    try: homes = [os.path.join(target, "home", d) for d in os.listdir(os.path.join(target, "home"))]
    except OSError: return
    for h in homes:
        try:
            st = os.stat(h)
            d = os.path.join(h, ".config", "lmg"); os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "oobe-pending"), "w") as f: f.write('{"kind": "upgrade", "version": "1.1"}\n')
            try: os.remove(os.path.join(d, "first-run-done"))
            except OSError: pass
            for p in (os.path.join(h, ".config"), d, os.path.join(d, "oobe-pending")): os.chown(p, st.st_uid, st.st_gid)
        except Exception as e:
            G.log("welcome marker failed for %s: %r" % (h, e))



CHOICES = "/run/lmg/choices.json"
SETUP_CSS = b"""
.setup-side { background-image: linear-gradient(to bottom, #0a1a3a, #060a14); border-right: 1px solid alpha(#00d0ff, 0.18); }
.setup-dot { color: alpha(#dbe9ff, 0.35); font-size: 13px; }
.setup-dot-on { color: #00d0ff; font-weight: 700; font-size: 13px; }
.setup-big { font-size: 28px; font-weight: 800; color: #ffffff; }
.setup-row { background-image: linear-gradient(to bottom, alpha(#ffffff, 0.06), alpha(#ffffff, 0.025)); border: 1px solid alpha(#ffffff, 0.08); border-radius: 14px; padding: 12px 16px; }
.setup-k { color: #8fb4e8; }
.setup-v { color: #ffffff; font-weight: 600; }
.setup-next { background-image: linear-gradient(to right, #0a55d6, #00a8e8); color: #fff; border-radius: 99px; padding: 9px 26px; border: none; font-weight: 700; }
.setup-next:hover { box-shadow: 0 0 18px alpha(#00d0ff, 0.55); }
.setup-back { background: transparent; border: 1px solid alpha(#ffffff, 0.14); border-radius: 99px; padding: 9px 22px; }
"""


def hw_info():
    ram = cpu = ""
    try:
        kb = int([l for l in open("/proc/meminfo") if l.startswith("MemTotal")][0].split()[1]); ram = "%.1f GB" % (kb / 1048576.0)
    except Exception: pass
    try: cpu = [l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")][0]
    except Exception: pass
    disks = []
    try:
        for l in sh(["lsblk", "-dn", "-o", "SIZE,MODEL,TYPE"]).stdout.splitlines():
            parts = l.split(None, 1)
            if parts and l.rstrip().endswith("disk"): disks.append(l.rsplit(None, 1)[0].strip())
    except Exception: pass
    return ram, cpu, ("UEFI" if os.path.isdir("/sys/firmware/efi") else "BIOS"), disks


class Setup(Gtk.Window):
    """The first pages of the installer: welcome + hardware check, the person's choices, ready. Then Calamares (or the upgrade)."""
    def __init__(self, on_done):
        super().__init__(title=t("set_title")); self.on_done = on_done; self.step = 0
        self.set_default_size(920, 600); self.set_position(Gtk.WindowPosition.CENTER); self.set_icon_name("lmg-install")
        prov = Gtk.CssProvider(); prov.load_from_data(SETUP_CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        self.s = load_settings()
        self.vals = {"light_mode": bool(self.s.get("light_mode")), "fancy_animations": bool(self.s.get("fancy_animations", True)), "sidebar_pinned": bool(self.s.get("sidebar_pinned"))}
        root = Gtk.Box(); self.add(root)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); side.get_style_context().add_class("setup-side"); side.set_size_request(250, -1); side.set_border_width(24)
        try:
            img = Gtk.Image.new_from_file("/usr/share/calamares/branding/lmgos/lmg-logo.png")
            pb = img.get_pixbuf()
            if pb: img.set_from_pixbuf(pb.scale_simple(96, 96, 2))
            side.pack_start(img, False, False, 0)
        except Exception: pass
        nm = Gtk.Label(label="LMG OS"); nm.get_style_context().add_class("setup-big"); side.pack_start(nm, False, False, 6)
        ver = Gtk.Label(label="v" + VERSION); ver.get_style_context().add_class("lmg-sub"); side.pack_start(ver, False, False, 0)
        side.pack_start(Gtk.Box(), False, False, 14)
        self.dots = []
        for k in ("set_side1", "set_side2", "set_side3"):
            l = Gtk.Label(label="○  " + t(k), xalign=0); l.get_style_context().add_class("setup-dot"); self.dots.append(l); side.pack_start(l, False, False, 5)
        root.pack_start(side, False, False, 0)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); right.set_border_width(30); root.pack_start(right, True, True, 0)
        self.stack = Gtk.Stack(); self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT); self.stack.set_transition_duration(260)
        self.stack.add_named(self.page_welcome(), "0"); self.stack.add_named(self.page_choices(), "1"); self.stack.add_named(self.page_ready(), "2")
        right.pack_start(self.stack, True, True, 0)
        row = Gtk.Box(spacing=10); row.set_halign(Gtk.Align.END)
        self.b_back = Gtk.Button(label=t("set_back")); self.b_back.get_style_context().add_class("setup-back"); self.b_back.connect("clicked", lambda *_: self.go(-1))
        self.b_next = Gtk.Button(label=t("set_next")); self.b_next.get_style_context().add_class("setup-next"); self.b_next.connect("clicked", lambda *_: self.go(1))
        row.pack_start(self.b_back, False, False, 0); row.pack_start(self.b_next, False, False, 0); right.pack_end(row, False, False, 0)
        self.refresh(); self.show_all(); self.b_back.hide() if self.step == 0 else None

    def head(self, ttl, sub):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        a = Gtk.Label(label=ttl, xalign=0); a.get_style_context().add_class("setup-big"); b.pack_start(a, False, False, 0)
        c = Gtk.Label(label=sub, xalign=0, wrap=True); c.get_style_context().add_class("lmg-sub"); b.pack_start(c, False, False, 0)
        return b

    def kv(self, k, v):
        r = Gtk.Box(spacing=12); r.get_style_context().add_class("setup-row")
        a = Gtk.Label(label=k, xalign=0); a.get_style_context().add_class("setup-k"); a.set_size_request(150, -1)
        c = Gtk.Label(label=v, xalign=0, wrap=True, hexpand=True); c.get_style_context().add_class("setup-v")
        r.pack_start(a, False, False, 0); r.pack_start(c, True, True, 0)
        return r

    def page_welcome(self):
        p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        p.pack_start(self.head(t("set_step1_t"), t("set_step1_s")), False, False, 4)
        ram, cpu, boot, disks = hw_info()
        p.pack_start(self.kv(t("set_ram"), ram or t("set_none")), False, False, 0)
        p.pack_start(self.kv(t("set_cpu"), cpu or t("set_none")), False, False, 0)
        p.pack_start(self.kv(t("set_boot"), t("set_uefi") if boot == "UEFI" else t("set_bios")), False, False, 0)
        p.pack_start(self.kv(t("set_disk"), "\n".join(disks) if disks else t("set_none")), False, False, 0)
        return p

    def switch_row(self, key, title, desc):
        r = Gtk.Box(spacing=14); r.get_style_context().add_class("setup-row")
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        a = Gtk.Label(label=title, xalign=0); a.get_style_context().add_class("setup-v"); col.pack_start(a, False, False, 0)
        d = Gtk.Label(label=desc, xalign=0, wrap=True); d.get_style_context().add_class("lmg-sub"); col.pack_start(d, False, False, 0)
        sw = Gtk.Switch(active=self.vals[key], valign=Gtk.Align.CENTER); sw.connect("notify::active", lambda w, _p: self.vals.__setitem__(key, w.get_active()))
        r.pack_start(col, True, True, 0); r.pack_end(sw, False, False, 0)
        return r

    def page_choices(self):
        p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        p.pack_start(self.head(t("set_step2_t"), t("set_step2_s")), False, False, 4)
        p.pack_start(self.switch_row("fancy_animations", t("set_fancy"), t("set_fancy_d")), False, False, 0)
        p.pack_start(self.switch_row("sidebar_pinned", t("set_pin"), t("set_pin_d")), False, False, 0)
        p.pack_start(self.switch_row("light_mode", t("set_light"), t("set_light_d")), False, False, 0)
        return p

    def page_ready(self):
        self.ready = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        return self.ready

    def fill_ready(self):
        for c in self.ready.get_children(): c.destroy()
        self.ready.pack_start(self.head(t("set_step3_t"), t("set_step3_s")), False, False, 4)
        for key, title in (("fancy_animations", "set_fancy"), ("sidebar_pinned", "set_pin"), ("light_mode", "set_light")):
            self.ready.pack_start(self.kv(t(title), t("set_on") if self.vals[key] else t("set_off")), False, False, 0)
        self.ready.show_all()

    def refresh(self):
        for i, l in enumerate(self.dots):
            l.set_text(("●  " if i == self.step else "○  ") + t(("set_side1", "set_side2", "set_side3")[i]))
            ctx = l.get_style_context(); ctx.remove_class("setup-dot-on"); ctx.remove_class("setup-dot")
            ctx.add_class("setup-dot-on" if i == self.step else "setup-dot")
        self.stack.set_visible_child_name(str(self.step))
        self.b_back.set_visible(self.step > 0)
        self.b_next.set_label(t("set_go") if self.step == 2 else t("set_next"))

    def go(self, d):
        if d > 0 and self.step == 2:
            self.save(); self.destroy(); self.on_done(); return
        self.step = max(0, min(2, self.step + d))
        if self.step == 2: self.fill_ready()
        self.refresh()

    def save(self):
        try:
            os.makedirs(os.path.dirname(CHOICES), exist_ok=True)
            with open(CHOICES, "w") as f: json.dump(self.vals, f)
        except Exception as e:
            print("lmg: cannot save the choices:", e, file=sys.stderr)


class Win(Gtk.Window):
    def __init__(self):
        super().__init__(title=t("ins_title")); self.set_default_size(620, 420); self.set_position(Gtk.WindowPosition.CENTER); self.set_icon_name("lmg-install")
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); self.box.set_border_width(22); self.add(self.box)
        self.box.pack_start(heading(t("ins_title"), t("ins_sub")), False, False, 0)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); self.box.pack_start(self.body, True, True, 0)
        self.busy_label(t("ins_scanning")); self.show_all()
        in_thread(find_installs, self.found)

    def clear(self):
        for c in self.body.get_children(): c.destroy()

    def busy_label(self, text):
        self.clear(); l = Gtk.Label(label=text, xalign=0, wrap=True); self.body.pack_start(l, False, False, 0); self.body.show_all()

    def fresh(self, *_):
        """Start the normal installer (Calamares). This window waits and comes back with the reason if Calamares fails to start."""
        self.hide()
        log = "/tmp/lmg-calamares.log"
        def work():
            with open(log, "w") as f:
                p = subprocess.Popen(["calamares"], stdout=f, stderr=subprocess.STDOUT, env=os.environ)
                return p.wait()
        def done(rc):
            if rc == 0:
                Gtk.main_quit(); return
            tail = ""
            try: tail = "".join(open(log).readlines()[-8:])
            except OSError: pass
            if isinstance(rc, Exception): tail = str(rc) + "\n" + tail
            self.show(); self.clear()
            self.body.pack_start(Gtk.Label(label=t("ins_fresh_failed") + "\n\n" + tail, xalign=0, wrap=True, selectable=True), False, False, 0)
            b = Gtk.Button(label=t("ins_fresh")); b.set_halign(Gtk.Align.END); b.connect("clicked", self.fresh); self.body.pack_end(b, False, False, 0); self.body.show_all()
        in_thread(work, done)

    def found(self, res):
        if isinstance(res, Exception): res = []
        self.installs = res; self.clear()
        new = G.current_version("/")
        self.luks = [p for p in list_partitions() if p.get("fstype") == "crypto_LUKS"]
        if not res and not self.luks:
            return self.fresh()
        if not res:
            self.body.pack_start(Gtk.Label(label=t("ins_luks"), xalign=0, wrap=True), False, False, 0)
            row = Gtk.Box(spacing=8); row.set_halign(Gtk.Align.END)
            b1 = Gtk.Button(label=t("ins_fresh")); b1.connect("clicked", self.fresh)
            b2 = Gtk.Button(label=t("ins_unlock")); b2.get_style_context().add_class("suggested-action"); b2.connect("clicked", self.unlock)
            row.pack_start(b1, False, False, 0); row.pack_start(b2, False, False, 0); self.body.pack_end(row, False, False, 0); self.body.show_all()
            return
        l = Gtk.Label(label=t("ins_found"), xalign=0, wrap=True); self.body.pack_start(l, False, False, 0)
        self.sel = None; group = None
        for it in res:
            txt = "LMG OS %s  -  %s  (%s)%s" % (it["version"], it["dev"], it["size"], ("  -  " + it["host"]) if it["host"] else "")
            rb = Gtk.RadioButton.new_with_label_from_widget(group, txt); group = group or rb
            rb.connect("toggled", lambda b, i=it: b.get_active() and setattr(self, "sel", i)); self.body.pack_start(rb, False, False, 0)
        self.sel = res[0]
        newer = [i for i in res if G.is_newer(new, i["version"])]
        info = Gtk.Label(label=(t("ins_up_info").format(new) if newer else t("ins_same")), xalign=0, wrap=True); info.get_style_context().add_class("lmg-sub")
        self.body.pack_start(info, False, False, 0)
        row = Gtk.Box(spacing=8); row.set_halign(Gtk.Align.END)
        b_new = Gtk.Button(label=t("ins_fresh")); b_new.get_style_context().add_class("suggested-action" if not newer else "destructive-action"); b_new.connect("clicked", self.confirm_fresh)
        b_up = Gtk.Button(label=t("ins_upgrade")); b_up.get_style_context().add_class("suggested-action"); b_up.connect("clicked", self.start_upgrade); b_up.set_sensitive(bool(newer))
        row.pack_start(b_new, False, False, 0); row.pack_start(b_up, False, False, 0); self.body.pack_end(row, False, False, 0)
        self.body.show_all()

    def unlock(self, *_):
        d = Gtk.Dialog(title=t("ins_unlock"), transient_for=self, modal=True)
        e = Gtk.Entry(visibility=False, activates_default=True); e.set_margin_start(16); e.set_margin_end(16); e.set_margin_top(12); e.set_margin_bottom(8)
        d.get_content_area().pack_start(Gtk.Label(label=t("ins_pass")), False, False, 8); d.get_content_area().pack_start(e, False, False, 0)
        d.add_button(t("close"), Gtk.ResponseType.CANCEL); ok = d.add_button("OK", Gtk.ResponseType.OK); ok.set_can_default(True); d.set_default_response(Gtk.ResponseType.OK)
        d.show_all(); r = d.run(); pw = e.get_text(); d.destroy()
        if r != Gtk.ResponseType.OK: return
        self.busy_label(t("ins_scanning"))
        def work():
            unlock_luks(pw); return find_installs()
        in_thread(work, lambda res: self.found2(res))

    def found2(self, res):
        self.luks_tried = True
        if isinstance(res, Exception) or not res:
            self.clear(); self.body.pack_start(Gtk.Label(label=t("ins_nothing"), xalign=0, wrap=True), False, False, 0)
            b = Gtk.Button(label=t("ins_fresh")); b.set_halign(Gtk.Align.END); b.connect("clicked", self.fresh); self.body.pack_end(b, False, False, 0); self.body.show_all(); return
        self.found(res)

    def confirm_fresh(self, *_):
        if confirm(self, t("ins_fresh_q"), t("ins_fresh_detail")): self.fresh()

    def start_upgrade(self, *_):
        if not confirm(self, t("ins_up_q"), t("ins_up_detail")): return
        self.clear()
        self.bar = Gtk.ProgressBar(show_text=True); self.lbl = Gtk.Label(label="", xalign=0)
        self.body.pack_start(Gtk.Label(label=t("ins_upgrading"), xalign=0), False, False, 0); self.body.pack_start(self.bar, False, False, 0); self.body.pack_start(self.lbl, False, False, 0); self.body.show_all()
        def prog(p, text): GLib.idle_add(self.set_prog, p, text)
        in_thread(lambda: run_upgrade(self.sel["dev"], prog), self.upgraded)

    def set_prog(self, p, text):
        self.bar.set_fraction(max(0, min(1, p / 100.0))); self.bar.set_text("%d%%" % p); self.lbl.set_text(text or "")

    def upgraded(self, res):
        ok, msg = res if isinstance(res, tuple) else (False, str(res))
        self.clear()
        self.body.pack_start(Gtk.Label(label=t("ins_done") if ok else (t("ins_failed") + "\n" + msg), xalign=0, wrap=True), False, False, 0)
        b = Gtk.Button(label=t("ins_restart") if ok else t("close")); b.get_style_context().add_class("suggested-action"); b.set_halign(Gtk.Align.END)
        b.connect("clicked", lambda *_: (subprocess.Popen(["systemctl", "reboot"]) if ok else Gtk.main_quit()))
        self.body.pack_end(b, False, False, 0); self.body.show_all()


def lighten():
    """The installer copies ~2 GB while the compositor (picom: shadows, blur, animations) redraws every window - on a weak graphics chip that makes the
    installer slow and laggy. For the installer's lifetime there are no compositor effects and no GTK animations (the installed system is not touched)."""
    try: subprocess.run(["pkill", "-x", "picom"], timeout=5)
    except Exception: pass
    try: Gtk.Settings.get_default().set_property("gtk-enable-animations", False)
    except Exception: pass

def main():
    if "--fresh" in sys.argv:
        lighten()        # skip the search for an older system: straight to the installer
        os.execvp("sudo", ["sudo", "-E", "calamares"]) if os.geteuid() != 0 else os.execvp("calamares", ["calamares"])
    if "--preview-setup" in sys.argv:   # only for screenshots / tests: the setup pages without any system access
        s = load_settings(); init_i18n(s); load_css()
        sw = Setup(lambda: None); sw.connect("destroy", Gtk.main_quit)
        n = int(sys.argv[sys.argv.index("--preview-setup") + 1]) if len(sys.argv) > sys.argv.index("--preview-setup") + 1 else 0
        for _ in range(n): sw.go(1)
        Gtk.main(); return
    live = "boot=live" in open("/proc/cmdline").read()
    if not live:
        sys.exit("LMG OS is already installed.")
    if os.geteuid() != 0:
        os.execvp("sudo", ["sudo", "-E", sys.executable] + sys.argv)
    lighten()
    s = load_settings(); init_i18n(s); load_css()
    def open_main():
        w = Win(); w.connect("destroy", Gtk.main_quit)
    open_main()          # no questions before the installer (animations, sidebar, light mode): defaults apply; they can be changed in Settings later
    Gtk.main()


if __name__ == "__main__":
    main()
