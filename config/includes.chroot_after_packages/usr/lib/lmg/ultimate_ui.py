#!/usr/bin/python3
"""Ultimate Security dialog (Alt+F3): 5 second countdown you can cancel, then locks the system down."""
import subprocess, sys, os
sys.path.insert(0, "/usr/lib/lmg")
from lmgcommon import load_settings, init_i18n, load_css, t, Gtk, GLib

def main():
    init_i18n(load_settings()); load_css()
    if os.path.exists("/run/lmg/ultimate-active"):
        d = Gtk.MessageDialog(message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE, text=t("ult_title"))
        d.format_secondary_text(t("ult_already")); d.set_keep_above(True)
        d.add_button(t("ult_close"), Gtk.ResponseType.CLOSE); d.add_button(t("ult_off"), Gtk.ResponseType.OK)
        if d.run() == Gtk.ResponseType.OK:
            d.destroy()
            r = subprocess.run(["pkexec", "/usr/lib/lmg/bin/lmg-ultimate-off"], capture_output=True, text=True)
            e = Gtk.MessageDialog(message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.CLOSE, text=t("ult_title"))
            e.format_secondary_text(t("ult_off_done") if "ULTIMATE-SECURITY-OFF" in r.stdout else t("ult_off_fail")); e.set_keep_above(True); e.run()
        return
    d = Gtk.Dialog(title=t("ult_title")); d.set_default_size(520, 240); d.set_keep_above(True); d.set_position(Gtk.WindowPosition.CENTER)
    box = d.get_content_area(); box.set_spacing(10); box.set_border_width(20)
    h = Gtk.Label(); h.set_markup("<big><b>%s</b></big>" % t("ult_title")); box.pack_start(h, False, False, 0)
    m = Gtk.Label(label=t("ult_body")); m.set_line_wrap(True); box.pack_start(m, False, False, 0)
    c = Gtk.Label(); box.pack_start(c, False, False, 0)
    d.add_button(t("ult_cancel"), Gtk.ResponseType.CANCEL); d.add_button(t("ult_now"), Gtk.ResponseType.OK)
    left = [5]
    def tick():
        left[0] -= 1; c.set_text(t("ult_count").format(left[0]))
        if left[0] <= 0: d.response(Gtk.ResponseType.OK); return False
        return True
    c.set_text(t("ult_count").format(5)); GLib.timeout_add_seconds(1, tick); d.show_all()
    if d.run() != Gtk.ResponseType.OK: return
    d.destroy()
    r = subprocess.run(["pkexec", "/usr/lib/lmg/bin/lmg-ultimate", "on"], capture_output=True, text=True)
    ok = "ULTIMATE-SECURITY-ON" in r.stdout or "already" in r.stdout
    e = Gtk.MessageDialog(message_type=Gtk.MessageType.INFO if ok else Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.NONE, text=t("ult_title"))
    e.format_secondary_text(t("ult_done") if ok else t("ult_fail"))
    e.add_button(t("ult_close"), Gtk.ResponseType.CLOSE)
    if ok: e.add_button(t("ult_restart"), Gtk.ResponseType.OK)
    if e.run() == Gtk.ResponseType.OK: subprocess.Popen(["systemctl", "reboot"])

if __name__ == "__main__": main()
