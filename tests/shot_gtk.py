"""Screenshots of the native installer pages (mock mode, no disk is touched). usage: shot_gtk.py <repo> <outdir>"""
import os, sys
repo, out = sys.argv[1], sys.argv[2]
C = os.path.join(repo, "config/includes.chroot_after_packages")
os.environ.update(LMG_SETUP_MOCK="1", LMG_SETUP_NOFULL="1", LMG_SETUP_DEV="1", LMG_SETUP_WEB=C + "/usr/share/lmg/setup-ui", LMG_SETUP_FONTS=C + "/usr/share/lmg/oobe/fonts",
                  LMG_LOGO=C + "/usr/share/lmg/branding/logo-main.png", LMG_SETUP_WALL=C + "/usr/share/backgrounds/lmg/lmg-aurora.jpg", LMG_SETUP_LOG=out + "/engine.log")
sys.path.insert(0, C + "/usr/lib/lmg")
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import setup_gtk
os.makedirs(out, exist_ok=True)
app = setup_gtk.App(); app.INFO["variant"] = "net"
lang = sys.argv[3] if len(sys.argv) > 3 else "en"
if lang == "fa": app.S["lang"] = "fa"; app.S["langId"] = "fa"
steps = []
def shot(name):
    def f():
        w = app.win.get_window(); a = app.win.get_allocation()
        pb = Gdk.pixbuf_get_from_window(w, 0, 0, a.width, a.height); pb.savev(os.path.join(out, "%s-%s.png" % (lang, name)), "png", [], [])
    return f
def pid(p): return lambda: app.show(setup_gtk.ORDER.index(p))
S = app.S
def alongside():
    S["mode"] = "alongside"; app.pick_disk(app.DISKS[0]["dev"])
def manual():
    S["mode"] = "manual"; app.pick_disk(app.DISKS[0]["dev"])
def fill():
    S.update(fullname="Nikan Nourieh", username="nikan", hostname="lmg-pc", password="secret123", pw2="secret123", ok=True)
    for k, e in app.uent.items(): e.set_text(S[k])
def inst():
    app.show(setup_gtk.ORDER.index("ins")); app.pct = 42; app.ring.queue_draw()
    app.clear(app.tasks); app.tl = {}
    for i, k in enumerate(["partition", "format", "download", "configure", "initramfs", "bootloader", "finish"]):
        from setup_gtk import Gtk as G
        r = app.box(False, 10); d = app.lab("✔" if i < 2 else "●" if i == 2 else "○", "ok" if i < 2 else "dim", False); r.pack_start(d, False, False, 0); r.pack_start(app.lab(app.t("t_" + k), "rowt" if i <= 2 else "dim"), False, False, 0); app.tasks.pack_start(r, False, False, 0)
    app.tasks.show_all(); app.detail.set_text("512 / 1310 MB"); app.tip.set_text(app.t("tips")[0])
seq = [(pid("lang"), 600, "lang"), (pid("check"), 600, "check"), (pid("net"), 100, None), (lambda: app.net_check(), 1500, "net"), (pid("disk"), 200, None), (alongside, 1500, "disk-alongside"),
       (lambda: (S.__setitem__("mode", "erase"), app.render_modes(), app.render_body(), app.update_nav()), 600, "disk-erase"), (manual, 1500, "disk-manual"),
       (pid("region"), 600, "region"), (pid("user"), 300, None), (fill, 400, "user"), (pid("sum"), 800, "sum"), (inst, 800, "install")]
def run(i=0):
    if i >= len(seq): Gtk.main_quit(); return False
    fn, delay, name = seq[i]
    try: fn()
    except Exception as e: import traceback; traceback.print_exc()
    def after():
        if name:
            try: shot(name)()
            except Exception as e: print("shot failed", name, e)
        GLib.idle_add(run, i + 1); return False
    GLib.timeout_add(delay, after); return False
GLib.timeout_add(1500, run)
app.run(); os._exit(0)
