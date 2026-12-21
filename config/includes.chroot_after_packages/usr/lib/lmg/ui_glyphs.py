"""LMG UI glyphs: one hand-drawn line-icon family (24x24 grid, 1.8 stroke, round caps) for the sidebars and page banners of the LMG apps.
Drawn as plain SVG strings and rendered on demand (white, to sit on the coloured badges); nothing is installed as files."""
S = 'fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"'
def _p(*d): return "".join('<path d="%s"/>' % x for x in d)
def _c(cx, cy, r, fill=False): return '<circle cx="%s" cy="%s" r="%s"%s/>' % (cx, cy, r, ' fill="#fff"' if fill else "")
def _r(x, y, w, h, rx=2): return '<rect x="%s" y="%s" width="%s" height="%s" rx="%s"/>' % (x, y, w, h, rx)

_SHIELD = "M12 3l8 3v6c0 4.5-3.2 7.8-8 9-4.8-1.2-8-4.5-8-9V6z"
_CORNERS = "M4 8V6a2 2 0 0 1 2-2h2M16 4h2a2 2 0 0 1 2 2v2M20 16v2a2 2 0 0 1-2 2h-2M8 20H6a2 2 0 0 1-2-2v-2"
_FOLDER = "M3 7a2 2 0 0 1 2-2h4l2 2.5h8a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"
_POWER = _p("M12 3.5v8", "M6.4 6.9a8 8 0 1 0 11.2 0")
_MONITOR = _r(3, 4, 18, 12) + _p("M8 20h8M12 16v4")
_TASKBAR = _r(3, 5, 18, 14) + _p("M3 15h18M7 17.5h.01M10 17.5h.01")
_SLIDERS = _p("M4 6h9M19 6h1M4 12h3M13 12h7M4 18h11M21 18h-1") + _c(16, 6, 2.2) + _c(10, 12, 2.2) + _c(17.5, 18, 2.2)
_WIN = _r(3, 8, 12, 11) + _p("M3 11.5h12M8 8V6.5A1.5 1.5 0 0 1 9.5 5H19a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-1")
_GRID4 = _r(4, 4, 7, 7, 1.8) + _r(13, 4, 7, 7, 1.8) + _r(4, 13, 7, 7, 1.8) + _r(13, 13, 7, 7, 1.8)
_WRENCH = _p("M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z")
_BUOY = _c(12, 12, 9) + _c(12, 12, 3.6) + _p("M5.6 5.6l3.9 3.9M14.5 14.5l3.9 3.9M18.4 5.6l-3.9 3.9M9.5 14.5l-3.9 3.9")
_PULSE = _p("M3 12h4l3-8 4 16 3-8h4")
_DISK = _p("M3 15l2.5-8.5A2 2 0 0 1 7.4 5h9.2a2 2 0 0 1 1.9 1.5L21 15M3 15v3a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-3M3 15h18M17 17.5h.01M13.5 17.5h.01")
_INFO = _c(12, 12, 9) + _p("M12 11v5.5") + _c(12, 7.7, 1.1, True)
_CHIP = _r(6, 6, 12, 12) + _r(9.5, 9.5, 5, 5, 1) + _p("M9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3")
_BACKUP = _p("M12 4v11M7.5 11L12 15.5 16.5 11M4 19h16")
_GLOBE = _c(12, 12, 9) + _p("M3 12h18M12 3c3.2 3.2 3.2 14.8 0 18M12 3c-3.2 3.2-3.2 14.8 0 18")
_LOCK = _r(5, 11, 14, 10) + _p("M8 11V8a4 4 0 0 1 8 0v3M12 15v2")

GLYPHS = {
    # LMG Settings
    "about": _INFO, "display": _MONITOR, "power": _p("M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"), "startup": _POWER,
    "appearance": _p("M12 3a9 9 0 1 0 0 18c1.2 0 1.8-.9 1.8-1.8 0-.5-.3-.9-.3-1.4 0-.9.7-1.5 1.6-1.5H17a4 4 0 0 0 4-4C21 6.5 17 3 12 3z") + _c(7.6, 11, .9, True) + _c(10.2, 7.2, .9, True) + _c(14.6, 7.4, .9, True),
    "taskbar": _TASKBAR, "desktop": _p(_FOLDER), "windows": _WIN, "sidebar": _r(3, 4, 18, 16) + _p("M15 4v16M18 9h.01M18 12h.01"),
    "livewall": _r(3, 5, 18, 14, 2.5) + _p("M10.5 9.3v5.4l4.5-2.7z"), "touchpad": _r(3, 5, 18, 14) + _p("M3 15h18M12 15v4"),
    "keyboard": _r(2.5, 6, 19, 12) + _p("M6.5 10h.01M10 10h.01M14 10h.01M17.5 10h.01M7.5 14h9"), "screenshot": _p(_CORNERS) + _c(12, 12, 3),
    "record": _c(12, 12, 9) + _c(12, 12, 3.8, True), "facelock": _p(_CORNERS) + _p("M9.2 10v1.4M14.8 10v1.4M9.5 15c.7.8 1.5 1.2 2.5 1.2s1.8-.4 2.5-1.2"),
    "tools": _WRENCH,
    # Control Panel
    "welcome": _p("M3 11l9-8 9 8M5.5 9.5V20h4.5v-5.5h4V20h4.5V9.5"), "update": _p("M20 11a8 8 0 0 0-14.5-3.5L4 9M4 4v5h5M4 13a8 8 0 0 0 14.5 3.5L20 15M20 20v-5h-5"),
    "upgrade": _c(12, 12, 9) + _p("M12 16.5V8M8.2 11.8L12 8l3.8 3.8"), "backup": _BACKUP, "repair": _BUOY, "ram": _r(2.5, 6.5, 19, 9.5, 1.5) + _p("M7 10.5v1.5M11 10.5v1.5M15 10.5v1.5M6 16v2.5M10 16v2.5M14 16v2.5M18 16v2.5"),
    "disk": _DISK, "hardware": _CHIP, "drivers": _p("M9 3v5M15 3v5M6 8h12v3.5a6 6 0 0 1-12 0zM12 17.5V21"), "test": _PULSE,
    "accounts": _c(9, 8, 3.6) + _p("M2.5 20a6.5 6.5 0 0 1 13 0M16 4.6a3.6 3.6 0 0 1 0 6.8M18.5 14.6a6.5 6.5 0 0 1 3 5.4"),
    # LMG Customize
    "presets": _p("M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9zM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z"),
    "colors": _p("M12 3s6.2 6.3 6.2 10.6a6.2 6.2 0 0 1-12.4 0C5.8 9.3 12 3 12 3z M9 14a3 3 0 0 0 3 3"),
    "panel": _TASKBAR, "icons": _GRID4, "fonts": _p("M5 7V5h14v2M12 5v14M9 19h6"), "tiling": _r(3, 3, 18, 18) + _p("M12 3v18M12 12h9"),
    "mouse": _p("M12 3a6 6 0 0 0-6 6v6a6 6 0 0 0 12 0V9a6 6 0 0 0-6-6zM12 7v4"), "boot": _POWER,
    # Minesword Services
    "svc_tools": _GRID4, "svc_usb": _p("M9 3h6v6H9zM7 9h10v10a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2zM11 5.5h.01M13 5.5h.01"),
    "svc_clean": _p("M19 3l-7.2 7.2M9.8 10.2l4 4M4 20c0-3.2 1.6-6 5.8-9.8l4 4C10 18.4 7.2 20 4 20z"), "svc_drivers": _p("M9 3v5M15 3v5M6 8h12v3.5a6 6 0 0 1-12 0zM12 17.5V21"),
    "svc_boot": _BUOY, "svc_services": _SLIDERS, "svc_firewall": _p(_SHIELD) + _p("M8.8 12l2.2 2.2 4.2-4.4"), "svc_backup": _BACKUP,
    "svc_health": _PULSE, "svc_startup": _c(12, 12, 9) + _p("M10.3 8.6v6.8l5.4-3.4z"), "svc_logs": _p("M6 3h8l5 5v13H6zM14 3v5h5M9 13h6M9 17h6"),
    "svc_net": _p("M2.5 9a15 15 0 0 1 19 0M5.6 12.5a10.5 10.5 0 0 1 12.8 0M8.9 16a6 6 0 0 1 6.2 0") + _c(12, 19.4, 1.1, True),
    "svc_big": _c(12, 12, 9) + _p("M12 3v9h9"),
    "svc_t_space": _c(12, 12, 9) + _p("M12 3v9h9"), "svc_t_net": _GLOBE, "svc_t_disk": _DISK, "svc_t_info": _INFO, "svc_t_priv": _LOCK, "svc_t_files": _p(_FOLDER), "svc_t_fix": _WRENCH,
    # Game Center
    "lib": _p("M7 6h10a4 4 0 0 1 4 4v4a3 3 0 0 1-5.3 1.9L14 14H10l-1.7 1.9A3 3 0 0 1 3 14v-4a4 4 0 0 1 4-4zM7 10h4M9 8v4M16 11h.01M18 9.5h.01"),
    "cat": _p("M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"), "set": _SLIDERS,
}

_cache = {}
def pixbuf(key, size):
    """The glyph as a white pixbuf of size x size pixels (None if the key has no glyph or SVG loading is not available)."""
    k = (key, size)
    if k in _cache: return _cache[k]
    pb = None
    try:
        from gi.repository import GdkPixbuf
        svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="%d" height="%d"><g %s>%s</g></svg>' % (size, size, S, GLYPHS[key])
        ld = GdkPixbuf.PixbufLoader.new_with_type("svg"); ld.write(svg.encode()); ld.close(); pb = ld.get_pixbuf()
    except Exception: pb = None
    _cache[k] = pb; return pb
