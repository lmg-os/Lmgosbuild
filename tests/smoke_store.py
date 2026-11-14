#!/usr/bin/python3
"""Opens the real LMG Store window (WebKit) on the real Flathub and takes screenshots of the main pages. Run under xvfb."""
import os, subprocess, sys
OUT = sys.argv[1] if len(sys.argv) > 1 else "out"; os.makedirs(OUT, exist_ok=True)
os.environ.update(LMG_STORE_WEB="config/includes.chroot_after_packages/usr/share/lmg/store", LMG_STORE_MOCK="1", LMG_LOGO="config/includes.chroot_after_packages/usr/share/lmg/branding/logo-main.png",
                  WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS="1", LMG_USER_HOME=os.path.abspath(OUT + "/home"), LMG_DESKTOP_DIR=os.path.abspath(OUT + "/home/Desktop"))
os.makedirs(OUT + "/home/.config/lmg", exist_ok=True)
sys.path.insert(0, "config/includes.chroot_after_packages/usr/lib/lmg")
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0"); gi.require_version("WebKit2", "4.1")
from gi.repository import Gtk, Gdk, GLib, WebKit2
import store_server
srv = store_server.Server()
win = Gtk.Window(title="LMG Store"); win.set_default_size(1180, 760); win.move(0, 0)
view = WebKit2.WebView.new_with_context(WebKit2.WebContext.new_ephemeral())
win.add(view); win.show_all(); view.load_uri(srv.url)
L = os.environ.get("STORE_LANG", "en")
steps = [(6, "0", "00-pick-" + L), (14, "document.querySelector('#pick [data-l=%s]').click()" % L, "01-home-" + L), (4, "document.getElementById('view').scrollTop=520", "02-home-scrolled-" + L),
         (3, "go('app:flatpak:org.videolan.VLC')", "03-detail-" + L), (4, "document.getElementById('view').scrollTop=420", "04-detail-scrolled-" + L),
         (3, "document.querySelector('[data-get]').click()", "05-installing-" + L), (4, "go('cat:Game')", "06-games-" + L),
         (6, "go('q:blender')", "07-search-" + L), (5, "go('windows')", "08-windows-" + L)]
state = {"i": 0}
def shot(name):
    subprocess.run(["import", "-window", "root", "%s/store-%s.png" % (OUT, name)]); print("shot", name, flush=True)
def nxt():
    i = state["i"]
    if i >= len(steps): Gtk.main_quit(); return False
    wait, js, name = steps[i]; state["i"] += 1
    view.run_javascript(js, None, None, None)
    GLib.timeout_add_seconds(wait, lambda: (shot(name), GLib.idle_add(nxt), False)[2]); return False
GLib.timeout_add_seconds(2, nxt)
GLib.timeout_add_seconds(150, Gtk.main_quit)
Gtk.main(); sys.stdout.flush(); os._exit(0)
