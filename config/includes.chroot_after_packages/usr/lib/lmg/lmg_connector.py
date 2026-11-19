#!/usr/bin/python3
"""LMG Connector (desktop side): shows the pairing code and controls the connector server that the Android app talks to."""
import json, os, signal, subprocess, sys, time
sys.path.insert(0, "/usr/lib/lmg")
from lmgcommon import *

SERVER = "/usr/lib/lmg/connector/lmg_connector_server.py"
sys.path.insert(0, "/usr/lib/lmg/connector")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "connector"))
import lmg_send
STATUS = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "lmg-connector-%d.json" % os.getuid())
AUTOSTART = os.path.expanduser("~/.config/autostart/lmg-connector-server.desktop")


def pick_ip(ips):
    """The address a phone on the same network is most likely to reach: private ranges first."""
    for pre in ("192.168.", "10.", "172."):
        for ip in ips:
            if ip.startswith(pre): return ip
    return ips[0] if ips else ""


class QrArea(Gtk.DrawingArea):
    """A QR code for a text (here: the address of the phone app on this computer)."""
    def __init__(self, size=210):
        super().__init__(); self.set_size_request(size, size); self.size = size; self.matrix = None
        self.connect("draw", self.on_draw)

    def set_text(self, text):
        try:
            import qrcode
            q = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M); q.add_data(text); q.make(fit=True)
            self.matrix = q.get_matrix() if text else None
        except Exception:
            self.matrix = None
        self.queue_draw()

    def on_draw(self, _w, cr):
        cr.set_source_rgb(1, 1, 1); cr.paint()
        if not self.matrix: return False
        n = len(self.matrix); cell = self.size / n; cr.set_source_rgb(0, 0, 0)
        for y, row in enumerate(self.matrix):
            for x, on in enumerate(row):
                if on: cr.rectangle(x * cell, y * cell, cell + 0.5, cell + 0.5)
        cr.fill(); return False


def read_status():
    try:
        d = json.load(open(STATUS))
        os.kill(d["pid"], 0)
        return d
    except Exception:
        return None


class Win(Gtk.Window):
    def __init__(self):
        super().__init__(title=t("cn_title")); self.set_icon_name("lmg-connector")
        # wide, not tall: three columns side by side (pairing | phone app | files), so nothing falls below the bottom of the screen
        try:
            g = Gdk.Display.get_default().get_primary_monitor().get_workarea(); sw, sh = g.width, g.height
        except Exception: sw, sh = 1366, 768
        self.set_default_size(min(980, sw - 40), min(470, sh - 60))
        scroll = Gtk.ScrolledWindow(); scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC); self.add(scroll)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); root.set_border_width(18); scroll.add(root)
        root.pack_start(heading(t("cn_title"), t("cn_sub")), False, False, 0)
        cols = Gtk.Box(spacing=14, homogeneous=False); root.pack_start(cols, True, True, 0)
        def column(w):
            c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); c.set_size_request(w, -1); cols.pack_start(c, True, True, 0); return c
        def lab(**k):
            l = Gtk.Label(xalign=0, wrap=True, **k); l.set_max_width_chars(38); return l
        left, mid, right = column(300), column(250), column(300)
        # --- left: state, code, buttons, autostart
        self.state = Gtk.Label(label="", xalign=0); self.state.get_style_context().add_class("lmg-title"); left.pack_start(card(self.state), False, False, 0)
        c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        c.pack_start(Gtk.Label(label=t("cn_code"), xalign=0), False, False, 0)
        self.code = Gtk.Label(xalign=0); self.code.set_markup("<span size='xx-large' weight='bold'>------</span>"); self.code.set_selectable(True); c.pack_start(self.code, False, False, 0)
        self.addr = lab(label="", selectable=True); c.pack_start(self.addr, False, False, 0)
        self.client = lab(label=""); c.pack_start(self.client, False, False, 0)
        self.audio = lab(label=""); c.pack_start(self.audio, False, False, 0)
        left.pack_start(card(c), False, False, 0)
        bar = Gtk.Box(spacing=8); left.pack_start(bar, False, False, 0)
        self.btn = Gtk.Button(label=t("cn_start")); self.btn.get_style_context().add_class("suggested-action"); self.btn.connect("clicked", self.toggle); bar.pack_start(self.btn, False, False, 0)
        self.btn_new = Gtk.Button(label=t("cn_newcode")); self.btn_new.connect("clicked", self.newcode); bar.pack_start(self.btn_new, False, False, 0)
        r = Gtk.Box(spacing=12); r.pack_start(lab(label=t("cn_autostart")), True, True, 0)
        self.auto = Gtk.Switch(active=os.path.exists(AUTOSTART)); self.auto.connect("notify::active", self.set_auto); r.pack_end(self.auto, False, False, 0)
        left.pack_start(card(r), False, False, 0)
        # --- middle: the phone app (QR)
        self.qr_title = lab(label=t("cn_qr")); mid.pack_start(self.qr_title, False, False, 0)
        self.qr = QrArea(210); self.qr.set_halign(Gtk.Align.START); mid.pack_start(self.qr, False, False, 0); self.qr_text = None
        self.app = lab(label="", selectable=True); mid.pack_start(self.app, False, False, 0)
        tip = lab(label=t("cn_tip")); tip.get_style_context().add_class("lmg-sub"); mid.pack_end(tip, False, False, 0)
        # --- right: files
        ft = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        h = Gtk.Label(label=t("cn_files_title"), xalign=0); h.get_style_context().add_class("lmg-title"); ft.pack_start(h, False, False, 0)
        ft.pack_start(lab(label=t("cn_files_hint")), False, False, 0)
        fb = Gtk.Box(spacing=8); ft.pack_start(fb, False, False, 0)
        b1 = Gtk.Button(label=t("cn_send_files")); b1.connect("clicked", self.pick_files); fb.pack_start(b1, False, False, 0)
        b2 = Gtk.Button(label=t("cn_send_clip")); b2.connect("clicked", self.send_clip); fb.pack_start(b2, False, False, 0)
        self.sendmsg = lab(label=""); ft.pack_start(self.sendmsg, False, False, 0)
        rh = Gtk.Box(spacing=8); rh.pack_start(Gtk.Label(label=t("cn_recv"), xalign=0), True, True, 0)
        b3 = Gtk.Button(label=t("cn_open_dl")); b3.connect("clicked", self.open_dl); rh.pack_end(b3, False, False, 0); ft.pack_start(rh, False, False, 0)
        self.recv = lab(label="", selectable=True); ft.pack_start(self.recv, False, False, 0)
        right.pack_start(card(ft), False, False, 0)
        self.drag_dest_set(Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("text/uri-list", 0, 0)], Gdk.DragAction.COPY); self.connect("drag-data-received", self.dropped)
        self.s = load_settings(); self.show_all(); self.qr.set_visible(False); self.qr_title.set_visible(False); self.refresh(); GLib.timeout_add(1000, self.refresh)

    def refresh(self):
        d = read_status()
        if d:
            self.state.set_text(t("cn_running")); self.btn.set_label(t("cn_stop")); self.btn_new.set_sensitive(True)
            c = d["code"]; self.code.set_markup("<span size='xx-large' weight='bold'>%s %s</span>" % (c[:3], c[3:]))
            self.addr.set_text(t("cn_address") + ": " + ", ".join(d["ips"]) if d["ips"] else t("cn_noip"))
            self.client.set_text(t("cn_connected").format(d["client"]) if d["client"] else t("cn_waiting"))
            self.audio.set_text("Sound / صدا: " + str(d.get("audio", "")))
            ip = pick_ip(d["ips"]); url = "http://%s:%d/lmg-connector.apk" % (ip, d["http"]) if d.get("http") and ip else ""
            if url != self.qr_text: self.qr_text = url; self.qr.set_text(url)
            self.qr.set_visible(bool(url)); self.qr_title.set_visible(bool(url))
            self.app.set_text(t("cn_app").format(ip, d["http"]) if url else "")
        else:
            self.state.set_text(t("cn_stopped")); self.btn.set_label(t("cn_start")); self.btn_new.set_sensitive(False)
            self.code.set_markup("<span size='xx-large' weight='bold'>------</span>"); self.addr.set_text(""); self.client.set_text(""); self.audio.set_text(""); self.app.set_text(""); self.qr.set_visible(False); self.qr_title.set_visible(False)
        self.show_received(); return True

    def report(self, n, msg):
        self.sendmsg.set_text(t("cn_sent_n").format(n) if n else t("cn_not_sent").format(msg))

    def sent_done(self, r):
        if isinstance(r, tuple): self.report(*r)
        else: self.report(0, str(r))

    def send_paths(self, paths):
        if not read_status() or not (read_status() or {}).get("client"): self.sendmsg.set_text(t("cn_nophone")); return
        in_thread(lambda: lmg_send.send(paths), self.sent_done)

    def pick_files(self, *_):
        dlg = Gtk.FileChooserDialog(title=t("cn_pick"), parent=self, action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_OPEN, Gtk.ResponseType.OK); dlg.set_select_multiple(True)
        if dlg.run() == Gtk.ResponseType.OK: files = dlg.get_filenames()
        else: files = []
        dlg.destroy()
        if files: self.send_paths(files)

    def send_clip(self, *_):
        txt = lmg_send.clipboard_text()
        if not txt: return
        if not (read_status() or {}).get("client"): self.sendmsg.set_text(t("cn_nophone")); return
        in_thread(lambda: lmg_send.send([], txt), self.sent_done)

    def dropped(self, _w, _ctx, _x, _y, data, _info, _time):
        from urllib.parse import urlparse, unquote
        paths = [unquote(urlparse(u).path) for u in data.get_uris() if u.startswith("file://")]
        if paths: self.send_paths(paths)

    def open_dl(self, *_):
        d = os.path.join(os.path.expanduser("~/Downloads"), "LMG Connector")
        try:
            d = (json.load(open(STATUS + ".received")) or {}).get("dir", d)
        except Exception: pass
        os.makedirs(d, exist_ok=True); subprocess.Popen(["xdg-open", d], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def show_received(self):
        try:
            names = [f["name"] for f in json.load(open(STATUS + ".received")).get("files", [])[:6]]
        except Exception: names = []
        self.recv.set_text("\n".join(names) if names else t("cn_recv_none"))

    def toggle(self, *_):
        d = read_status()
        if d:
            try: os.kill(d["pid"], signal.SIGTERM)
            except OSError: pass
            return
        if not self.s.get("connector_fw"):                      # once: let the phone through the firewall (private networks only)
            try:
                subprocess.run(admin_cmd("connector-fw"), timeout=120); self.s["connector_fw"] = True; save_settings(self.s)
            except Exception: pass
        subprocess.Popen([sys.executable, SERVER], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    def newcode(self, *_):
        open(STATUS + ".newcode", "w").close()

    def set_auto(self, sw, _p):
        try:
            if sw.get_active():
                os.makedirs(os.path.dirname(AUTOSTART), exist_ok=True)
                open(AUTOSTART, "w").write("[Desktop Entry]\nType=Application\nName=LMG Connector\nExec=%s %s\nX-GNOME-Autostart-enabled=true\n" % (sys.executable, SERVER))
            elif os.path.exists(AUTOSTART): os.remove(AUTOSTART)
        except OSError: pass


def main():
    s = load_settings(); init_i18n(s); load_css()
    w = Win(); w.connect("destroy", Gtk.main_quit); Gtk.main()


if __name__ == "__main__":
    main()
