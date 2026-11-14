#!/usr/bin/python3
"""LMG OS installer window (compact edition): a full-screen page served by setup_server. Exit 0 = finished (restart asked)."""
import os, signal, sys
sys.path.insert(0, "/usr/lib/lmg")
os.environ.setdefault("WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS", "1")
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0"); gi.require_version("WebKit2", "4.1")
from gi.repository import Gtk, Gdk, GLib, WebKit2
import setup_server

DEV = "--dev" in sys.argv or os.environ.get("LMG_SETUP_DEV") == "1"


def main():
    srv = setup_server.Server()
    scr = Gdk.Screen.get_default()
    win = Gtk.Window(title="LMG OS Setup"); win.set_icon_name("lmg-install")
    win.set_default_size(min(scr.get_width(), 1280), min(scr.get_height(), 800))
    win.override_background_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(0.02, 0.03, 0.07, 1))
    win.connect("delete-event", lambda *a: not DEV)                 # closing it by accident must not abandon the install
    ctx = WebKit2.WebContext.new_ephemeral()
    view = WebKit2.WebView.new_with_context(ctx)
    st = view.get_settings(); st.set_enable_developer_extras(DEV); st.set_media_playback_requires_user_gesture(False)
    st.set_hardware_acceleration_policy(WebKit2.HardwareAccelerationPolicy.NEVER)       # works in virtual machines and on old graphics
    view.set_background_color(Gdk.RGBA(0.02, 0.03, 0.07, 1))
    view.connect("context-menu", lambda *a: True)
    view.connect("web-process-terminated", lambda v, r: (view.reload(), True)[1])
    win.add(view); win.show_all()
    if not DEV: win.fullscreen()
    view.load_uri(srv.url)
    GLib.timeout_add_seconds(40, lambda: (Gtk.main_quit() if not srv.ready else None, False)[1])
    if DEV: GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: (Gtk.main_quit(), False)[1])
    Gtk.main()
    srv.stop()
    return 0 if srv.ready else 3


if __name__ == "__main__":
    rc = main(); sys.stdout.flush(); os._exit(rc)
