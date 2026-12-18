#!/usr/bin/python3
"""LMG Quick Settings: Wi-Fi, Bluetooth, airplane mode, volume, microphone, brightness, battery, Do Not Disturb and the power buttons in one small window."""
import os, re, shutil, subprocess, sys
sys.path.insert(0, "/usr/lib/lmg")
from lmgcommon import *

def L(en, fa): return fa if current_language() == "fa" else en
DND = os.path.expanduser("~/.cache/lmg/dnd")

def run(cmd, timeout=4):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception: return ""

def wifi_state():
    on = run(["nmcli", "radio", "wifi"]).strip() == "enabled"
    ssid = ""
    if on:
        for l in run(["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"]).splitlines():
            if l.startswith("yes:"): ssid = l[4:]; break
    return on, ssid

def bt_blocked():
    o = run(["rfkill", "list", "bluetooth"])
    if not o.strip(): return None                       # no adapter
    return "Soft blocked: yes" in o or "Hard blocked: yes" in o

def airplane():
    o = run(["rfkill", "list"])
    return bool(o.strip()) and "Soft blocked: no" not in o and "Hard blocked: no" in o

def volume():
    o = run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"]); m = re.search(r"(\d+)%", o)
    muted = "yes" in run(["pactl", "get-sink-mute", "@DEFAULT_SINK@"])
    return (int(m.group(1)) if m else None), muted

def mic_muted(): return "yes" in run(["pactl", "get-source-mute", "@DEFAULT_SOURCE@"])

def bright_get():
    for d in sorted(os.listdir("/sys/class/backlight")) if os.path.isdir("/sys/class/backlight") else []:
        try:
            mx = int(open("/sys/class/backlight/%s/max_brightness" % d).read()); cur = int(open("/sys/class/backlight/%s/brightness" % d).read())
            return int(round(100 * cur / mx))
        except Exception: pass
    return None

def bright_set(pct):
    pct = max(5, min(100, int(pct)))
    if shutil.which("brightnessctl"): subprocess.run(["brightnessctl", "-q", "set", "%d%%" % pct], capture_output=True)
    else: subprocess.run(["xrandr", "--output", (run(["xrandr", "--listactivemonitors"]).split()[-1] if run(["xrandr", "--listactivemonitors"]).split() else "eDP-1"), "--brightness", "%.2f" % (pct / 100)], capture_output=True)

def battery():
    for d in sorted(os.listdir("/sys/class/power_supply")) if os.path.isdir("/sys/class/power_supply") else []:
        if d.startswith("BAT"):
            try:
                cap = int(open("/sys/class/power_supply/%s/capacity" % d).read()); st = open("/sys/class/power_supply/%s/status" % d).read().strip()
            except Exception: continue
            tm = ""
            if shutil.which("upower"):
                o = run(["upower", "-i", "/org/freedesktop/UPower/devices/battery_" + d])
                m = re.search(r"time to (?:empty|full):\s+(.+)", o); tm = m.group(1).strip() if m else ""
            return cap, st, tm
    return None

class Win(Gtk.Window):
    def __init__(self):
        super().__init__(title=L("Quick Settings", "تنظیمات سریع")); self.set_default_size(420, 560); self.set_icon_name("lmg-quick-settings"); self.set_position(Gtk.WindowPosition.CENTER)
        self.lock = False
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for m in ("start", "end", "top", "bottom"): getattr(root, "set_margin_" + m)(16)
        self.add(root)
        root.pack_start(heading(L("Quick Settings", "تنظیمات سریع")), False, False, 0)
        def sw_row(title):
            r = Gtk.Box(spacing=10); lab = Gtk.Label(xalign=0); lab.set_markup("<b>%s</b>" % title); sub = Gtk.Label(xalign=0); sub.get_style_context().add_class("lmg-sub")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); v.pack_start(lab, False, False, 0); v.pack_start(sub, False, False, 0)
            sw = Gtk.Switch(valign=Gtk.Align.CENTER); r.pack_start(v, True, True, 0); r.pack_end(sw, False, False, 0); return r, sw, sub
        tiles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        r, self.wifi, self.wifi_sub = sw_row("Wi-Fi"); tiles.pack_start(r, False, False, 0)
        r, self.bt, self.bt_sub = sw_row("Bluetooth"); tiles.pack_start(r, False, False, 0)
        r, self.air, self.air_sub = sw_row(L("Airplane mode", "حالت هواپیما")); tiles.pack_start(r, False, False, 0)
        r, self.dnd, self.dnd_sub = sw_row(L("Do Not Disturb", "مزاحم نشوید")); tiles.pack_start(r, False, False, 0)
        root.pack_start(card(tiles), False, False, 0)
        sl = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.vol, self.vol_l, self.mute = self.slider(sl, L("Volume", "صدا"), True)
        self.bri, self.bri_l, _ = self.slider(sl, L("Brightness", "روشنایی"), False)
        mrow = Gtk.Box(spacing=10); self.mic = Gtk.ToggleButton(label=L("Microphone off", "میکروفون خاموش")); mrow.pack_start(self.mic, False, False, 0); sl.pack_start(mrow, False, False, 0)
        root.pack_start(card(sl), False, False, 0)
        self.bat = Gtk.Label(xalign=0); bc = Gtk.Box(); bc.pack_start(self.bat, True, True, 0); root.pack_start(card(bc), False, False, 0)
        pr = Gtk.Box(spacing=8)
        for lab, cmd in ((L("Lock", "قفل"), "lmg-lock"), (L("Sleep", "خواب"), "xfce4-session-logout --suspend"), (L("Restart", "راه‌اندازی مجدد"), "xfce4-session-logout --reboot"), (L("Shut down", "خاموش"), "xfce4-session-logout --halt")):
            b = Gtk.Button(label=lab); b.connect("clicked", lambda *_, c=cmd: spawn(c.split())); pr.pack_start(b, True, True, 0)
        root.pack_end(pr, False, False, 0)
        so = Gtk.Button(label=L("All settings", "همه‌ی تنظیمات")); so.connect("clicked", lambda *_: spawn(["lmg-settings"])); root.pack_end(so, False, False, 0)
        self.wifi.connect("state-set", self.on_wifi); self.bt.connect("state-set", self.on_bt); self.air.connect("state-set", self.on_air); self.dnd.connect("state-set", self.on_dnd)
        self.vol.connect("value-changed", lambda s: not self.lock and in_thread(lambda: subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "%d%%" % int(s.get_value())])))
        self.bri.connect("value-changed", lambda s: not self.lock and in_thread(lambda: bright_set(s.get_value())))
        self.mute.connect("toggled", lambda b: not self.lock and in_thread(lambda: subprocess.run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "1" if b.get_active() else "0"])))
        self.mic.connect("toggled", lambda b: not self.lock and in_thread(lambda: subprocess.run(["pactl", "set-source-mute", "@DEFAULT_SOURCE@", "1" if b.get_active() else "0"])))
        scrollable_window(self); self.show_all(); self.refresh(); GLib.timeout_add_seconds(3, self.refresh)

    def slider(self, box, title, with_mute):
        h = Gtk.Box(spacing=10); lab = Gtk.Label(label=title, xalign=0); lab.set_size_request(90, -1); h.pack_start(lab, False, False, 0)
        s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1); s.set_draw_value(True); s.set_hexpand(True); h.pack_start(s, True, True, 0)
        m = None
        if with_mute: m = Gtk.ToggleButton(label=L("Mute", "بی‌صدا")); h.pack_start(m, False, False, 0)
        box.pack_start(h, False, False, 0); return s, h, m

    def refresh(self):
        if self.get_window() is None: return True
        def get():
            return wifi_state(), bt_blocked(), volume(), mic_muted(), bright_get(), battery(), airplane()
        def got(r):
            if isinstance(r, Exception): return
            (won, ssid), bt, (vol, muted), mm, br, bat, air = r
            self.lock = True
            self.wifi.set_active(won); self.wifi_sub.set_text(ssid if ssid else (L("On", "روشن") if won else L("Off", "خاموش")))
            self.bt.set_sensitive(bt is not None); self.bt.set_active(bt is False); self.bt_sub.set_text(L("No adapter", "آداپتور ندارد") if bt is None else (L("On", "روشن") if bt is False else L("Off", "خاموش")))
            self.air.set_active(air); self.air_sub.set_text(L("Turns every radio off", "همه‌ی ارتباط‌های بی‌سیم را خاموش می‌کند"))
            d = os.path.exists(DND); self.dnd.set_active(d); self.dnd_sub.set_text(L("Only urgent messages appear", "فقط پیام‌های فوری نشان داده می‌شوند") if d else L("Notifications are shown", "اعلان‌ها نشان داده می‌شوند"))
            if vol is not None: self.vol.set_value(vol)
            self.mute.set_active(muted); self.mic.set_active(mm)
            self.bri_l.set_visible(br is not None); 
            if br is not None: self.bri.set_value(br)
            if bat: self.bat.set_markup("<b>%s</b>  %d%%  -  %s%s" % (L("Battery", "باتری"), bat[0], {"Charging": L("charging", "در حال شارژ"), "Discharging": L("on battery", "روی باتری"), "Full": L("full", "پر")}.get(bat[1], bat[1]), ("  (%s)" % bat[2]) if bat[2] else ""))
            else: self.bat.set_markup("<b>%s</b>  %s" % (L("Battery", "باتری"), L("none (desktop computer)", "ندارد (کامپیوتر رومیزی)")))
            self.lock = False
        in_thread(get, got); return True

    def on_wifi(self, sw, st):
        if not self.lock: in_thread(lambda: subprocess.run(["nmcli", "radio", "wifi", "on" if st else "off"]), lambda _: GLib.timeout_add(900, self.refresh))
        return False
    def on_bt(self, sw, st):
        if not self.lock: in_thread(lambda: subprocess.run(["rfkill", "unblock" if st else "block", "bluetooth"]), lambda _: GLib.timeout_add(500, self.refresh))
        return False
    def on_air(self, sw, st):
        if not self.lock:
            def do():
                if st: subprocess.run(["nmcli", "radio", "all", "off"]); subprocess.run(["rfkill", "block", "all"])
                else: subprocess.run(["rfkill", "unblock", "all"]); subprocess.run(["nmcli", "radio", "all", "on"])
            in_thread(do, lambda _: GLib.timeout_add(1200, self.refresh))
        return False
    def on_dnd(self, sw, st):
        if self.lock: return False
        try:
            if st: os.makedirs(os.path.dirname(DND), exist_ok=True); open(DND, "w").close()
            elif os.path.exists(DND): os.remove(DND)
        except OSError: pass
        GLib.timeout_add(200, self.refresh); return False

def main():
    s = load_settings(); init_i18n(s); load_css(); w = Win(); w.connect("destroy", Gtk.main_quit); Gtk.main()
if __name__ == "__main__": main()
