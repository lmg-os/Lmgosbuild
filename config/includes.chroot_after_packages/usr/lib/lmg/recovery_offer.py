#!/usr/bin/python3
"""After an upgrade to LMG OS 2 the system has no repair copy yet (the old upgrader could not make one). A few minutes after sign-in this window offers to
create it (about 2 GB download); Later asks again in a week, Never stops asking. Also see Control Panel > Repair."""
import json, os, shutil, subprocess, sys, time
sys.path.insert(0, "/usr/lib/lmg"); sys.path.insert(0, "/usr/lib/lmg/modules")
import recovery_lib as RC

FLAG = os.path.expanduser("~/.config/lmg/recovery-offer.json")

def state():
    try: return json.load(open(FLAG))
    except Exception: return {}

def save(d):
    os.makedirs(os.path.dirname(FLAG), exist_ok=True); json.dump(d, open(FLAG, "w"))

def should_offer(now=None, free=None, online=True, live=False, st=None, have_image=None):
    """Pure decision, tested: offer once the image is missing, there is room (4 GB free), internet, and the user did not say never / later."""
    now = now or time.time(); st = state() if st is None else st
    if live or (RC.status("/")["present"] if have_image is None else have_image): return False
    if st.get("never") or st.get("later", 0) > now: return False
    if (shutil.disk_usage("/").free if free is None else free) < 4 << 30: return False
    return online

def online():
    try: return b"connected" in subprocess.run(["nmcli", "-t", "-f", "STATE", "general"], capture_output=True, timeout=10).stdout
    except Exception: return False

def main():
    live = "boot=live" in open("/proc/cmdline").read()
    if not should_offer(free=None, online=online(), live=live): return 0
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk, GLib
    from lmgcommon import load_settings, init_i18n, load_css, admin_cmd, stream_cmd
    from settings_more import L
    init_i18n(load_settings()); load_css()
    d = Gtk.MessageDialog(message_type=Gtk.MessageType.QUESTION, text=L("Create the LMG OS repair copy?", "کپی ترمیم LMG OS ساخته شود؟"))
    d.format_secondary_text(L("It lets \"LMG OS Repair Options\" fix the system if it ever cannot start, and your files stay safe. It downloads about 2 GB once and needs 2 GB of disk space.",
                              "با آن، «LMG OS Repair Options» می‌تواند در صورت روشن نشدن سیستم آن را ترمیم کند و فایل‌هایت سالم می‌مانند. یک بار حدود ۲ گیگابایت دانلود می‌شود و ۲ گیگابایت جا می‌خواهد."))
    d.add_button(L("Never", "هرگز"), 1); d.add_button(L("Later", "بعداً"), 2); d.add_button(L("Create now", "همین حالا"), 3)
    r = d.run()
    if r == 3:
        bar = Gtk.ProgressBar(show_text=True); d.get_message_area().pack_start(bar, False, False, 6); bar.show()
        for b in d.get_action_area().get_children(): b.set_sensitive(False)
        def line(l):
            if l.startswith("PCT "): p = l.split(" ", 2); bar.set_fraction(int(p[1]) / 100.0); bar.set_text("%s%%" % p[1])
            return False
        def done(rc): d.destroy(); Gtk.main_quit()
        stream_cmd(admin_cmd("recovery-refresh"), line, done); d.show(); Gtk.main(); return 0
    st = state()
    if r == 1: st["never"] = True
    else: st["later"] = time.time() + 7 * 86400
    save(st); d.destroy(); return 0

if __name__ == "__main__":
    sys.exit(main())
