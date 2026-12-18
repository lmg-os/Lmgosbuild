"""The taskbar group of options, built once and shown in both Settings and LMG Customize (same options, same saved file)."""
from lmgcommon import *
from modules.settings_more import L, group, combo_row, sw_row, note
import taskbar_lib as TB

def build(settings, save):
    """settings: the settings dict (we keep settings['taskbar']); save(): persists it. Returns a card widget. Changes apply live."""
    cfg = TB.normalize(settings.get("taskbar"))
    state = {"old": dict(cfg), "tid": 0}
    def changed(k, v):
        cfg[k] = v; settings["taskbar"] = dict(cfg); save()
        if state["tid"]: GLib.source_remove(state["tid"])
        def go():
            state["tid"] = 0; old = state["old"]; state["old"] = dict(cfg)
            import threading; threading.Thread(target=TB.apply, args=(dict(cfg), old), daemon=True).start(); return False
        state["tid"] = GLib.timeout_add(500, go)
    rows = [combo_row(L("Window buttons", "دکمه‌های پنجره"), (("icons", L("Icons only", "فقط آیکون")), ("text", L("Icon and title", "آیکون و عنوان"))), "text" if cfg["labels"] else "icons", lambda v: changed("labels", v == "text")),
            combo_row(L("Group windows of one program", "گروه‌بندی پنجره‌های یک برنامه"), (("never", L("Never", "هرگز")), ("auto", L("When the bar is full", "وقتی نوار پر شد")), ("always", L("Always", "همیشه"))), cfg["grouping"], lambda v: changed("grouping", v)),
            sw_row(L("Show windows of all desktops", "نمایش پنجره‌های همهٔ میزهای کار"), cfg["all_workspaces"], lambda v: changed("all_workspaces", v)),
            sw_row(L("Show the date next to the clock", "نمایش تاریخ کنار ساعت"), cfg["clock_date"], lambda v: changed("clock_date", v)),
            sw_row(L("Quick-launch icons (browser, files, ...)", "آیکون‌های اجرای سریع (مرورگر، فایل‌ها، ...)"), cfg["launchers"], lambda v: changed("launchers", v)),
            sw_row(L("Notification area (tray)", "ناحیهٔ اعلان (سینی)"), cfg["tray"], lambda v: changed("tray", v)),
            sw_row(L("Volume", "صدا"), cfg["volume"], lambda v: changed("volume", v)),
            sw_row(L("Internet speed (download / upload)", "سرعت اینترنت (دانلود / آپلود)"), cfg["netspeed"], lambda v: changed("netspeed", v)),
            sw_row(L("Battery and power", "باتری و برق"), cfg["battery"], lambda v: changed("battery", v)),
            note(L("Size, position, hiding and clock format are above; colours are in LMG Customize → Panel.", "اندازه، جایگاه، حالت و رنگ تسک‌بار در LMG Customize ← پنل است."))]
    return group(L("Taskbar", "تسک‌بار"), *rows)
