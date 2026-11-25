"""Minesword Office, the parts that need no window: the list of apps, the project files (our own extensions on top of the ODF formats), blank files, the recent-projects
list, and reading apt's progress. LibreOffice is the engine (downloaded the first time); everything the user sees around it is ours."""
import json, os, re, shutil, subprocess, time, zipfile

NAME = "Minesword Office"
DOCS = os.path.expanduser("~/Documents/Minesword Office")
RECENT = os.path.expanduser("~/.config/lmg/office/recent.json")
SOFFICE = ("/usr/bin/soffice", "/usr/lib/libreoffice/program/soffice")
PACKAGES = ["libreoffice-writer", "libreoffice-calc", "libreoffice-impress", "libreoffice-draw", "libreoffice-base", "libreoffice-math", "libreoffice-gtk3",
            "libreoffice-style-colibre", "libreoffice-l10n-fa", "libreoffice-l10n-zh-cn", "fonts-crosextra-carlito", "fonts-crosextra-caladea", "fonts-liberation2",
            "fonts-vazirmatn", "fonts-noto-core", "fonts-noto-cjk"]
APPROX_MB = 500

# Only public formats: projects are plain .docx / .xlsx / .pptx / .odg / .odf / .odb files that open anywhere.
APPS = [
    {"id": "doc", "en": "Documents", "fa": "اسناد", "d_en": "Letters, reports, books", "d_fa": "نامه، گزارش، کتاب", "lo": "--writer", "ext": ".docx", "color": "#3B82F6", "like": "Word", "like_fa": "ورد",
     "open": [".docx", ".doc", ".odt", ".rtf", ".txt"]},
    {"id": "sheet", "en": "Spreadsheets", "fa": "صفحه‌گسترده", "d_en": "Tables, formulas, charts", "d_fa": "جدول، فرمول، نمودار", "lo": "--calc", "ext": ".xlsx", "color": "#22C55E", "like": "Excel", "like_fa": "اکسل",
     "open": [".xlsx", ".xls", ".ods", ".csv"]},
    {"id": "slide", "en": "Presentations", "fa": "ارائه", "d_en": "Slides with animation", "d_fa": "اسلاید با انیمیشن", "lo": "--impress", "ext": ".pptx", "color": "#F97316", "like": "PowerPoint", "like_fa": "پاورپوینت",
     "open": [".pptx", ".ppt", ".odp", ".pps", ".ppsx"]},
    {"id": "base", "en": "Databases", "fa": "پایگاه داده", "d_en": "Forms, queries, reports", "d_fa": "فرم، پرس‌وجو، گزارش", "lo": "--base", "ext": ".odb", "color": "#A855F7", "like": "Access", "like_fa": "اکسس",
     "open": [".odb"]},
    {"id": "draw", "en": "Diagrams", "fa": "نمودار و طراحی", "d_en": "Flowcharts, drawings, posters", "d_fa": "فلوچارت، نقاشی، پوستر", "lo": "--draw", "ext": ".odg", "color": "#14B8A6", "like": "Visio", "like_fa": "ویزیو",
     "open": [".odg", ".vsdx", ".vsd"]},
    {"id": "math", "en": "Formulas", "fa": "فرمول", "d_en": "Maths and science equations", "d_fa": "معادلات ریاضی و علمی", "lo": "--math", "ext": ".odf", "color": "#EC4899", "like": "Equation Editor", "like_fa": "ویرایشگر معادله",
     "open": [".odf"]},
    {"id": "pdf", "en": "PDF Editor", "fa": "ویرایش PDF", "d_en": "Open and change PDF files", "d_fa": "باز کردن و ویرایش PDF", "lo": "--draw", "ext": ".pdf", "color": "#EF4444", "like": "Acrobat", "like_fa": "اکروبات",
     "open": [".pdf"]},
]
BY_ID = {a["id"]: a for a in APPS}
EXT_APP = {e: a["id"] for a in APPS for e in a["open"]}
MIMES_OPEN = ["application/vnd.openxmlformats-officedocument.wordprocessingml.document", "application/msword", "application/vnd.oasis.opendocument.text", "application/rtf",
              "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application/vnd.ms-excel", "application/vnd.oasis.opendocument.spreadsheet",
              "application/vnd.openxmlformats-officedocument.presentationml.presentation", "application/vnd.ms-powerpoint", "application/vnd.oasis.opendocument.presentation",
              "application/vnd.oasis.opendocument.graphics", "application/vnd.oasis.opendocument.formula", "application/vnd.oasis.opendocument.database"]

def soffice():
    for p in SOFFICE:
        if os.path.exists(p): return p
    return shutil.which("soffice")

def installed(): return bool(soffice())

def app_for(path):
    """Which Minesword Office app opens this file (by its extension)."""
    return EXT_APP.get(os.path.splitext(path)[1].lower())

def launch_cmd(path=None, app=None):
    s = soffice() or "soffice"; a = BY_ID.get(app or (app_for(path) if path else "doc"))
    cmd = [s, "--nologo", "--norestore"]
    if path and a["id"] == "pdf": cmd += ["--infilter=draw_pdf_import", path]
    elif path: cmd += [path]
    else: cmd += [a["lo"]]
    return cmd

# ---------- new projects ----------
def blank_bytes(app, rtl=False):
    import office_blank
    if app not in office_blank.BUILDERS: raise ValueError("no blank file for " + app)
    return office_blank.BUILDERS[app](rtl)

def safe_name(name):
    import unicodedata
    n = unicodedata.normalize("NFC", name or "")
    n = re.sub(r'[\\/:*?"<>|\x00-\x1f\u200e\u200f\u202a-\u202e\u2066-\u2069]', "_" if False else "", n)   # path characters and invisible direction marks out
    n = re.sub(r'[\\/:*?"<>|]', "_", n).strip(". ")[:80]
    return n or "Untitled"

def new_project(app, name, base=None, rtl=False):
    """Creates <Documents>/Minesword Office/<App>/<name><ext> (never overwrites: Name 2, Name 3...). Returns the path."""
    a = BY_ID[app]; folder = os.path.join(base or DOCS, a["en"]); os.makedirs(folder, exist_ok=True)
    stem = safe_name(name); path = os.path.join(folder, stem + a["ext"]); i = 2
    while os.path.exists(path): path = os.path.join(folder, "%s %d%s" % (stem, i, a["ext"])); i += 1
    with open(path, "wb") as f: f.write(blank_bytes(app, rtl))
    return path

# ---------- recent projects ----------
def load_recent(path=RECENT):
    try: items = json.load(open(path))
    except Exception: return []
    return [i for i in items if isinstance(i, dict) and os.path.exists(i.get("path", ""))]

def add_recent(p, path=RECENT, keep=40):
    app = app_for(p)
    if not app: return
    items = [i for i in load_recent(path) if i["path"] != p]
    items.insert(0, {"path": p, "app": app, "time": int(time.time())})
    os.makedirs(os.path.dirname(path), exist_ok=True); tmp = path + ".new"
    json.dump(items[:keep], open(tmp, "w")); os.replace(tmp, path)

def forget(p, path=RECENT):
    items = [i for i in load_recent(path) if i["path"] != p]
    os.makedirs(os.path.dirname(path), exist_ok=True); json.dump(items, open(path, "w"))

def projects(app=None, recent_path=RECENT, base=None):
    """Previous projects, newest first: the recent list plus every file of that kind in the Minesword Office folder."""
    seen, out = set(), []
    for i in load_recent(recent_path): seen.add(i["path"]); out.append(dict(i, time=int(os.path.getmtime(i["path"]))))
    root = base or DOCS
    for a in APPS:
        d = os.path.join(root, a["en"])
        if a["id"] == "pdf" or not os.path.isdir(d): continue
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if os.path.splitext(f)[1].lower() in a["open"] and p not in seen and not f.startswith((".~", "~$")): seen.add(p); out.append({"path": p, "app": a["id"], "time": int(os.path.getmtime(p))})
    out.sort(key=lambda i: -i["time"])
    return [i for i in out if not app or i["app"] == app]

def ago(t, now=None, fa=False):
    d = max(0, (now or time.time()) - t)
    for sec, en, pe in ((86400 * 30, "month", "ماه"), (86400 * 7, "week", "هفته"), (86400, "day", "روز"), (3600, "hour", "ساعت"), (60, "minute", "دقیقه")):
        if d >= sec:
            n = int(d // sec)
            return ("%d %s پیش" % (n, pe)) if fa else "%d %s%s ago" % (n, en, "" if n == 1 else "s")
    return "الان" if fa else "just now"

# ---------- the download page ----------
def parse_apt_status(line, state):
    """Reads one line of `apt-get -o APT::Status-Fd=1` and returns (percent 0-100, text) or None. Download counts for the first 60 %, unpacking/setting up for the rest."""
    p = line.strip().split(":")
    try:
        if p[0] == "dlstatus": return (min(60, int(float(p[2]) * 0.6)), "Downloading...")
        if p[0] == "pmstatus" and p[1] != "dpkg-exec":
            state["pm"] = float(p[2]); return (60 + int(state["pm"] * 0.4), (p[3] if len(p) > 3 else "Installing...")[:80])
    except (IndexError, ValueError): return None
    return None

MARK = "<!-- minesword-office -->"
REG_ITEMS = MARK + """
<item oor:path="/org.openoffice.Office.Common/Misc"><prop oor:name="SymbolStyle" oor:op="fuse"><value>colibre</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Misc"><prop oor:name="ShowTipOfTheDay" oor:op="fuse"><value>false</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Save/Document"><prop oor:name="WarnAlienFormat" oor:op="fuse"><value>false</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/I18N/CTL"><prop oor:name="CTLFont" oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/I18N/CJK"><prop oor:name="CJKFont" oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Linguistic/General"><prop oor:name="DefaultLocale_CTL" oor:op="fuse"><value>fa-IR</value></prop></item>
<item oor:path="/org.openoffice.Office.Linguistic/General"><prop oor:name="DefaultLocale_CJK" oor:op="fuse"><value>zh-CN</value></prop></item>
<item oor:path="/org.openoffice.Office.Writer/DefaultFont"><prop oor:name="StandardCTL" oor:op="fuse"><value>Vazirmatn</value></prop></item>
<item oor:path="/org.openoffice.Office.Writer/DefaultFont"><prop oor:name="HeadingCTL" oor:op="fuse"><value>Vazirmatn</value></prop></item>
<item oor:path="/org.openoffice.Office.Writer/DefaultFont"><prop oor:name="StandardCJK" oor:op="fuse"><value>Noto Sans CJK SC</value></prop></item>
<item oor:path="/org.openoffice.Office.Writer/DefaultFont"><prop oor:name="HeadingCJK" oor:op="fuse"><value>Noto Sans CJK SC</value></prop></item>
"""
REG_HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\n'

def tune_profile(home=None):
    """Settings that make LibreOffice feel like part of Minesword Office and keep Persian, Arabic and Chinese text correct: modern icons, complex-script and Asian
    support switched on, Vazirmatn / Noto CJK as their default fonts, no tip-of-the-day or file-format nagging. Merged into an existing profile once."""
    d = os.path.join(home or os.path.expanduser("~"), ".config/libreoffice/4/user"); f = os.path.join(d, "registrymodifications.xcu")
    os.makedirs(d, exist_ok=True)
    if not os.path.exists(f): open(f, "w").write(REG_HEAD + REG_ITEMS + "</oor:items>\n"); return True
    s = open(f, encoding="utf-8").read()
    if MARK in s or "</oor:items>" not in s: return False
    open(f, "w", encoding="utf-8").write(s.replace("</oor:items>", REG_ITEMS + "</oor:items>")); return True

def register_user(home=None):
    """Makes Minesword Office the opener of the common office formats for this user (needed on systems upgraded from an older image). Safe to repeat."""
    home = home or os.path.expanduser("~"); marker = os.path.join(home, ".config/lmg/office/registered")
    if os.path.exists(marker): return False
    cfg = os.path.join(home, ".config/mimeapps.list"); lines = open(cfg).read().splitlines() if os.path.exists(cfg) else []
    if "[Default Applications]" not in lines: lines.append("[Default Applications]")
    i = lines.index("[Default Applications]") + 1
    for m in MIMES_OPEN:
        if not any(l.startswith(m + "=") for l in lines): lines.insert(i, "%s=minesword-office.desktop;" % m)
    os.makedirs(os.path.dirname(cfg), exist_ok=True); open(cfg, "w").write("\n".join(lines) + "\n")
    os.makedirs(os.path.dirname(marker), exist_ok=True); open(marker, "w").write("1"); return True
