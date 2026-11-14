"""LMG OS 1.2: the LMG Cursor theme becomes the pointer. Only people still on the old default (Adwaita) are switched;
anyone who chose another pointer theme keeps it."""
import subprocess

def migrate(ctx):
    r = subprocess.run(["xfconf-query", "-c", "xsettings", "-p", "/Gtk/CursorThemeName"], capture_output=True, text=True)
    have = r.stdout.strip() if r.returncode == 0 else ""
    if have in ("", "Adwaita", "default", "DMZ-White"):
        subprocess.run(["xfconf-query", "-c", "xsettings", "-p", "/Gtk/CursorThemeName", "-n", "-t", "string", "-s", "LMG-Cursor"], capture_output=True, text=True)
