#!/usr/bin/python3
"""Notification daemon on a virtual screen: a notification must come in from the RIGHT edge, rest at the right, and leave to the right; D-Bus calls work."""
import importlib.machinery, importlib.util, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg/bin/lmg-notifyd")
ld = importlib.machinery.SourceFileLoader("lmgnotifyd", P); spec = importlib.util.spec_from_loader("lmgnotifyd", ld); m = importlib.util.module_from_spec(spec); ld.exec_module(m)
from gi.repository import GLib, Gio, Gtk, Gdk
svc = m.Service(); info = Gio.DBusNodeInfo.new_for_xml(m.XML); loop = GLib.MainLoop(); xs = []; log = {}
def acquired(conn, name): svc.conn = conn; conn.register_object(m.PATH, info.interfaces[0], lambda *a: svc.call(*a), None, None)
Gio.bus_own_name(Gio.BusType.SESSION, m.NAME, Gio.BusNameOwnerFlags.NONE, acquired, None, None)
def send():
    log["proc"] = subprocess.Popen(["gdbus", "call", "--session", "--dest", m.NAME, "--object-path", m.PATH, "--method", "org.freedesktop.Notifications.Notify", "Test", "0", "dialog-information", "Hello LMG", "Body <b>bold</b> & <weird>", "[]", "{}", "2500"], stdout=subprocess.PIPE, text=True)
    GLib.timeout_add(16, sample); return False
def sample():
    p = svc.popups.get(1)
    if p is not None and p.x is not None: xs.append((round(time.monotonic() - t0, 2), p.x, p.state))
    if time.monotonic() - t0 > 4.2: loop.quit(); return False
    return True
t0 = time.monotonic(); GLib.timeout_add(300, lambda: (send(), False)[1])
# gdbus is blocking: run it from a thread-free subprocess call inside the loop is fine for a quick call
loop.run()
log["reply"] = log["proc"].communicate(timeout=5)[0].strip()
assert m.clean_markup("a <b>x</b> & <weird>") == "a <b>x</b> &amp; ", m.clean_markup("a <b>x</b> & <weird>")
geo = Gdk.Display.get_default().get_monitor(0).get_geometry(); w = geo.width
print("reply:", log.get("reply")); first, rest, last = xs[0], xs[len(xs) // 2], xs[-1]
print("first", first, "middle", rest, "last", last, "screen width", w)
states = [s for _, _, s in xs]; assert "in" in states and "show" in states and "out" in states, states
assert first[1] > w - m.WIDTH + 100, "comes in from the right"
mid = [x for _, x, s in xs if s == "show"][0]; assert w - m.WIDTH - 60 <= mid < w - m.WIDTH + 1, mid
assert last[1] > mid, "leaves towards the right"
assert (log["reply"] or "").startswith("(uint32 1,"), log
print("notifyd ok")
