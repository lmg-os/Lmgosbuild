"""LMG Settings > Face Lock page and the add-my-face window."""
import json, os, subprocess, sys, threading
sys.path.insert(0, "/usr/lib/lmg"); sys.path.insert(0, "/usr/lib/lmg/modules")
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, GdkPixbuf
from lmgcommon import admin_cmd, stream_cmd
import face_lock as F
from settings_more import L, row, sw_row, group, note

def helper_json(*args):
    try: return json.loads(subprocess.run(admin_cmd(*args), capture_output=True, text=True, timeout=120).stdout.strip().splitlines()[-1])
    except Exception: return {}

def enroll_window(parent, on_done):
    """Shows the camera, collects 8 different looks of the face, then asks for the administrator password to save them."""
    d = Gtk.Dialog(title=L("Add my face", "افزودن صورت من"), transient_for=parent, modal=True); d.set_default_size(560, 560)
    box = d.get_content_area(); box.set_spacing(10); box.set_border_width(14)
    img = Gtk.Image(); box.pack_start(img, True, True, 0)
    msg = Gtk.Label(label=L("Look at the camera. Slowly turn your head a little to the left and to the right.", "به دوربین نگاه کنید. سر را کمی و آرام به چپ و راست بچرخانید.")); msg.set_line_wrap(True); box.pack_start(msg, False, False, 0)
    bar = Gtk.ProgressBar(); box.pack_start(bar, False, False, 0)
    d.add_button(L("Cancel", "لغو"), Gtk.ResponseType.CANCEL); d.show_all()
    state = {"stop": False}
    d.connect("response", lambda *a: state.update(stop=True))

    def work():
        import cv2, time
        try: eng = F.Engine()
        except Exception as e: GLib.idle_add(msg.set_text, "%s" % e); return
        cap = F.open_camera()
        if cap is None: GLib.idle_add(msg.set_text, L("The camera could not be opened. Is another program using it?", "دوربین باز نشد. برنامهٔ دیگری از آن استفاده می‌کند؟")); return
        feats, last = [], 0.0
        try:
            while not state["stop"] and len(feats) < 8:
                ok, frame = cap.read()
                if not ok: continue
                f = eng.face(frame); show = frame.copy()
                if f is not None:
                    x, y, w, h = [int(v) for v in f[:4]]; cv2.rectangle(show, (x, y), (x + w, y + h), (80, 220, 120), 2)
                    if time.time() - last > 0.8 and w > 120:
                        feats.append(eng.feature(frame, f)); last = time.time(); GLib.idle_add(bar.set_fraction, len(feats) / 8)
                rgb = cv2.cvtColor(show, cv2.COLOR_BGR2RGB); hgt, wid = rgb.shape[:2]
                pb = GdkPixbuf.Pixbuf.new_from_data(rgb.tobytes(), GdkPixbuf.Colorspace.RGB, False, 8, wid, hgt, wid * 3)
                GLib.idle_add(img.set_from_pixbuf, pb)
        finally: cap.release()
        if state["stop"] or len(feats) < 8: return
        GLib.idle_add(msg.set_text, L("Enter the administrator password to save your face.", "برای ذخیرهٔ صورت، رمز مدیر را وارد کنید."))
        r = subprocess.run(admin_cmd("facelock-store"), input=json.dumps(feats), capture_output=True, text=True)
        def fin():
            d.destroy(); on_done(r.returncode == 0)
        GLib.idle_add(fin)
    threading.Thread(target=work, daemon=True).start()
    d.run()
    if not state["stop"]: pass
    state["stop"] = True; d.destroy()

def page():
    import pwd
    me = pwd.getpwuid(os.getuid()).pw_name
    def read_state():
        c = F.load_cfg()                       # all readable without a password
        return {"models": F.models_ready(), "faces": 1 if F.enrolled(me) else 0, "lock": bool(c.get("lock")), "login": bool(c.get("login"))}
    st = read_state()
    status = Gtk.Label(xalign=0); status.set_line_wrap(True)
    def cam_text():
        c = F.cameras()
        if not c: return L("No camera found. Plug one in; this page updates by itself.", "دوربینی پیدا نشد. یکی وصل کنید؛ این صفحه خودش به‌روز می‌شود.")
        return ", ".join(x["name"] + (" (infrared)" if x["ir"] else "") for x in c)
    status.set_text(cam_text())
    GLib.timeout_add_seconds(3, lambda: (status.set_text(cam_text()), True)[1])
    warn = L("A normal camera can be fooled by a good photo or video. Face Lock only opens the lock screen and the login screen, never the administrator password, and the password always still works. An infrared camera is the safe kind. After every start you must sign in with the password once.",
             "دوربین معمولی با یک عکس یا ویدیوی خوب می‌تواند فریب بخورد. قفل چهره فقط قفل‌صفحه و ورود را باز می‌کند، هرگز رمز مدیر را، و رمز همیشه کار می‌کند. دوربین مادون‌قرمز نوع امن است. بعد از هر بار روشن‌شدن یک بار باید با رمز وارد شوید.")
    prog = Gtk.ProgressBar(); prog.set_no_show_all(True); plabel = Gtk.Label(xalign=0); plabel.set_line_wrap(True)
    install = Gtk.Button(label=L("Download and set up", "دانلود و راه‌اندازی")); add = Gtk.Button(label=L("Add my face", "افزودن صورت من"))
    rm = Gtk.Button(label=L("Remove my face", "حذف صورت من")); test = Gtk.Button(label=L("Test", "آزمایش"))
    lock_sw = sw_row(L("Unlock the lock screen with my face", "باز کردن قفل‌صفحه با صورت"), st["lock"], lambda v: set_cfg("lock", v))
    login_sw = sw_row(L("Sign in with my face", "ورود با صورت"), st["login"], lambda v: set_cfg("login", v), L("Not before the first password sign-in after a start.", "پیش از اولین ورود با رمز بعد از روشن‌شدن کار نمی‌کند."))
    def set_cfg(k, v): subprocess.run(admin_cmd("facelock-config", k, "on" if v else "off"))
    def refresh():
        st.update(read_state()); ready = st["models"]
        install.set_sensitive(not ready); install.set_label(L("Ready", "آماده") if ready else L("Download and set up", "دانلود و راه‌اندازی"))
        add.set_sensitive(ready and bool(F.cameras())); rm.set_sensitive(st["faces"] > 0); test.set_sensitive(st["faces"] > 0 and ready)
    def on_line(l):
        if l.startswith("PCT "):
            p, _, t = l[4:].partition(" "); prog.set_fraction(int(p) / 100); plabel.set_text(t)
        elif l.startswith("ERR "): plabel.set_text(l[4:])
    def installed(rc): prog.hide(); refresh(); plabel.set_text(L("Ready.", "آماده شد.") if rc == 0 else plabel.get_text())
    install.connect("clicked", lambda b: (prog.show(), stream_cmd(admin_cmd("facelock-install"), on_line, installed)))
    add.connect("clicked", lambda b: enroll_window(b.get_toplevel(), lambda ok: (refresh(), plabel.set_text(L("Your face is saved.", "صورت شما ذخیره شد.") if ok else L("Not saved.", "ذخیره نشد.")))))
    rm.connect("clicked", lambda b: (subprocess.run(admin_cmd("facelock-delete")), refresh()))
    def run_test(b):
        plabel.set_text(L("Look at the camera...", "به دوربین نگاه کنید..."))
        def w():
            u = os.environ.get("USER", ""); import pwd; u = pwd.getpwuid(os.getuid()).pw_name
            # the saved numbers are root-only; the test runs through the helper-free path only when the user can read them (never), so ask the helper
            r = subprocess.run(admin_cmd("facelock-test"), capture_output=True, text=True)
            GLib.idle_add(plabel.set_text, L("Recognised.", "شناسایی شد.") if r.returncode == 0 else L("Not recognised.", "شناسایی نشد."))
        threading.Thread(target=w, daemon=True).start()
    test.connect("clicked", run_test)
    bb = Gtk.Box(spacing=8); [bb.pack_start(x, False, False, 0) for x in (add, rm, test)]
    refresh()
    return [group(L("Face Lock", "قفل چهره"), row(L("Camera", "دوربین"), status), note(warn)),
            group(L("Set up", "راه‌اندازی"), row(L("Step 1: recognition files (about 40 MB)", "گام ۱: فایل‌های تشخیص (حدود ۴۰ مگابایت)"), install), prog, plabel,
                  row(L("Step 2: your face", "گام ۲: صورت شما"), bb)),
            group(L("Use it for", "استفاده برای"), lock_sw, login_sw)]
