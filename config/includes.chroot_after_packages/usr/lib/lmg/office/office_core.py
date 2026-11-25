"""Minesword Office, the parts that need no window: the list of apps, the project files (our own extensions on top of the ODF formats), blank files, the recent-projects
list, and reading apt's progress. LibreOffice is the engine (downloaded the first time); everything the user sees around it is ours."""
import json, os, re, shutil, subprocess, time, zipfile

NAME = "Minesword Office"
DOCS = os.path.expanduser("~/Documents/Minesword Office")
RECENT = os.path.expanduser("~/.config/lmg/office/recent.json")
SOFFICE = ("/usr/bin/soffice", "/usr/lib/libreoffice/program/soffice")
PACKAGES = ["libreoffice-writer", "libreoffice-calc", "libreoffice-impress", "libreoffice-draw", "libreoffice-base", "libreoffice-math", "libreoffice-gtk3",
            "libreoffice-style-colibre", "libreoffice-l10n-fa", "fonts-crosextra-carlito", "fonts-crosextra-caladea", "fonts-liberation2"]
APPROX_MB = 420

# id, English, Persian, short English/Persian description, LibreOffice switch, our extension, ODF mimetype, colour, what MS Office calls it (for the user's orientation)
APPS = [
    {"id": "doc", "en": "Documents", "fa": "اسناد", "d_en": "Letters, reports, books", "d_fa": "نامه، گزارش، کتاب", "lo": "--writer", "ext": ".mwdoc", "mime": "application/vnd.oasis.opendocument.text", "color": "#3B82F6", "like": "Word"},
    {"id": "sheet", "en": "Spreadsheets", "fa": "صفحه‌گسترده", "d_en": "Tables, formulas, charts", "d_fa": "جدول، فرمول، نمودار", "lo": "--calc", "ext": ".mwsheet", "mime": "application/vnd.oasis.opendocument.spreadsheet", "color": "#22C55E", "like": "Excel"},
    {"id": "slide", "en": "Presentations", "fa": "ارائه", "d_en": "Slides with animation", "d_fa": "اسلاید با انیمیشن", "lo": "--impress", "ext": ".mwslide", "mime": "application/vnd.oasis.opendocument.presentation", "color": "#F97316", "like": "PowerPoint"},
    {"id": "base", "en": "Databases", "fa": "پایگاه داده", "d_en": "Forms, queries, reports", "d_fa": "فرم، پرس‌وجو، گزارش", "lo": "--base", "ext": ".mwdata", "mime": "application/vnd.oasis.opendocument.base", "color": "#A855F7", "like": "Access"},
    {"id": "draw", "en": "Diagrams", "fa": "نمودار و طراحی", "d_en": "Flowcharts, drawings, posters", "d_fa": "فلوچارت، نقاشی، پوستر", "lo": "--draw", "ext": ".mwdraw", "mime": "application/vnd.oasis.opendocument.graphics", "color": "#14B8A6", "like": "Visio / Publisher"},
    {"id": "math", "en": "Formulas", "fa": "فرمول", "d_en": "Maths and science equations", "d_fa": "معادلات ریاضی و علمی", "lo": "--math", "ext": ".mwmath", "mime": "application/vnd.oasis.opendocument.formula", "color": "#EC4899", "like": "Equation Editor"},
    {"id": "pdf", "en": "PDF Editor", "fa": "ویرایش PDF", "d_en": "Open and change PDF files", "d_fa": "باز کردن و ویرایش PDF", "lo": "--draw", "ext": ".pdf", "mime": "application/pdf", "color": "#EF4444", "like": "Acrobat"},
]
BY_ID = {a["id"]: a for a in APPS}
OWN_EXT = {a["ext"]: a["id"] for a in APPS if a["ext"] != ".pdf"}
FOREIGN = {".docx": "doc", ".doc": "doc", ".odt": "doc", ".rtf": "doc", ".xlsx": "sheet", ".xls": "sheet", ".ods": "sheet", ".csv": "sheet", ".pptx": "slide", ".ppt": "slide",
           ".odp": "slide", ".odb": "base", ".odg": "draw", ".vsdx": "draw", ".odf": "math", ".pdf": "pdf"}

def soffice():
    for p in SOFFICE:
        if os.path.exists(p): return p
    return shutil.which("soffice")

def installed(): return bool(soffice())

def app_for(path):
    """Which Minesword Office app opens this file (our own extensions first, then the common office formats)."""
    ext = os.path.splitext(path)[1].lower()
    return OWN_EXT.get(ext) or FOREIGN.get(ext)

def launch_cmd(path=None, app=None):
    """The command that opens a project in LibreOffice. A file with our extension is a plain ODF file inside, so LibreOffice reads it by content."""
    s = soffice() or "soffice"; a = BY_ID.get(app or (app_for(path) if path else "doc"))
    cmd = [s, "--nologo", "--norestore"]
    if path and a["id"] == "pdf": cmd += ["--infilter=draw_pdf_import", path]
    elif path: cmd += [path]
    else: cmd += [a["lo"]]
    return cmd

# ---------- blank project files (ODF written by hand, so a new project needs no LibreOffice run) ----------
NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
      'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
      'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" '
      'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0" '
      'xmlns:math="http://www.w3.org/1998/Math/MathML" office:version="1.2"')
STYLES = ('<?xml version="1.0" encoding="UTF-8"?><office:document-styles %s><office:automatic-styles>'
          '<style:page-layout style:name="PM1"><style:page-layout-properties fo:page-width="%s" fo:page-height="%s" fo:margin-top="1cm" fo:margin-bottom="1cm" fo:margin-left="1cm" fo:margin-right="1cm"/></style:page-layout>'
          '</office:automatic-styles><office:master-styles><style:master-page style:name="Default" style:page-layout-name="PM1"/></office:master-styles></office:document-styles>')
BODY = {
    "doc": '<office:text><text:p/></office:text>',
    "sheet": '<office:spreadsheet><table:table table:name="Sheet1"><table:table-column table:number-columns-repeated="10"/><table:table-row table:number-rows-repeated="30"><table:table-cell table:number-columns-repeated="10"/></table:table-row></table:table></office:spreadsheet>',
    "slide": '<office:presentation><draw:page draw:name="Slide 1" draw:master-page-name="Default"/></office:presentation>',
    "draw": '<office:drawing><draw:page draw:name="Page 1" draw:master-page-name="Default"/></office:drawing>',
    "math": '<math:math><math:semantics><math:mrow/><math:annotation encoding="StarMath 5.0"/></math:semantics></math:math>',
}
MIMES = {"doc": "application/vnd.oasis.opendocument.text", "sheet": "application/vnd.oasis.opendocument.spreadsheet", "slide": "application/vnd.oasis.opendocument.presentation",
         "draw": "application/vnd.oasis.opendocument.graphics", "math": "application/vnd.oasis.opendocument.formula"}
ROOT = {"doc": "office:document-content", "sheet": "office:document-content", "slide": "office:document-content", "draw": "office:document-content"}

def blank_bytes(app):
    """A valid empty ODF file for the app, as bytes (zip). Not available for databases (LibreOffice's own wizard makes those)."""
    if app not in BODY: raise ValueError("no blank file for " + app)
    import io
    mime = MIMES[app]; buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), mime)                                   # first and stored, as the standard asks
        z.writestr("META-INF/manifest.xml", '<?xml version="1.0" encoding="UTF-8"?><manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">'
                   '<manifest:file-entry manifest:full-path="/" manifest:media-type="%s"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
                   '<manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/></manifest:manifest>' % mime, compress_type=zipfile.ZIP_DEFLATED)
        if app == "math":
            z.writestr("content.xml", '<?xml version="1.0" encoding="UTF-8"?>' + BODY["math"].replace("<math:math>", '<math:math xmlns:math="http://www.w3.org/1998/Math/MathML">', 1), compress_type=zipfile.ZIP_DEFLATED)
            z.writestr("styles.xml", '<?xml version="1.0" encoding="UTF-8"?><office:document-styles %s/>' % NS, compress_type=zipfile.ZIP_DEFLATED)
        else:
            size = ("21cm", "29.7cm") if app == "doc" else ("28cm", "15.75cm")
            z.writestr("content.xml", '<?xml version="1.0" encoding="UTF-8"?><office:document-content %s><office:body>%s</office:body></office:document-content>' % (NS, BODY[app]), compress_type=zipfile.ZIP_DEFLATED)
            z.writestr("styles.xml", STYLES % ((NS,) + size), compress_type=zipfile.ZIP_DEFLATED)
    return buf.getvalue()

def safe_name(name):
    n = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", (name or "").strip()).strip(". ")[:80]
    return n or "Untitled"

def new_project(app, name, base=None):
    """Creates <Documents>/Minesword Office/<App>/<name><ext> (never overwrites: Name 2, Name 3...). Returns the path."""
    a = BY_ID[app]; folder = os.path.join(base or DOCS, a["en"]); os.makedirs(folder, exist_ok=True)
    stem = safe_name(name); path = os.path.join(folder, stem + a["ext"]); i = 2
    while os.path.exists(path): path = os.path.join(folder, "%s %d%s" % (stem, i, a["ext"])); i += 1
    with open(path, "wb") as f: f.write(blank_bytes(app))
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
    """Previous projects, newest first: the recent list plus every project file found in the Minesword Office folder."""
    seen, out = set(), []
    for i in load_recent(recent_path): seen.add(i["path"]); out.append(dict(i, time=int(os.path.getmtime(i["path"]))))
    root = base or DOCS
    for a in APPS:
        d = os.path.join(root, a["en"])
        if a["ext"] == ".pdf" or not os.path.isdir(d): continue
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if f.endswith(a["ext"]) and p not in seen: seen.add(p); out.append({"path": p, "app": a["id"], "time": int(os.path.getmtime(p))})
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

REG_XCU = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<item oor:path="/org.openoffice.Office.Common/Misc"><prop oor:name="SymbolStyle" oor:op="fuse"><value>colibre</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Save/Document"><prop oor:name="WarnAlienFormat" oor:op="fuse"><value>false</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Misc"><prop oor:name="ShowTipOfTheDay" oor:op="fuse"><value>false</value></prop></item>
<item oor:path="/org.openoffice.Setup/Product"><prop oor:name="ooSetupLastVersion" oor:op="fuse"><value>99.0</value></prop></item>
</oor:items>"""

def tune_profile(home=None):
    """Settings that make LibreOffice feel like part of Minesword Office: modern icon set, no tip-of-the-day, no alien-format nag. Only when the user has no profile yet."""
    d = os.path.join(home or os.path.expanduser("~"), ".config/libreoffice/4/user"); f = os.path.join(d, "registrymodifications.xcu")
    if os.path.exists(f): return False
    os.makedirs(d, exist_ok=True); open(f, "w").write(REG_XCU); return True

MIME_XML = "/usr/share/mime/packages/minesword-office.xml"
def register_user(home=None):
    """For systems upgraded from an older image: tell the user's desktop about our file types so a double-click opens Minesword Office. Safe to repeat."""
    home = home or os.path.expanduser("~"); d = os.path.join(home, ".local/share/mime"); marker = os.path.join(home, ".config/lmg/office/registered")
    if os.path.exists(marker) or not os.path.exists(MIME_XML): return False
    os.makedirs(os.path.join(d, "packages"), exist_ok=True); shutil.copy(MIME_XML, os.path.join(d, "packages/minesword-office.xml"))
    try: subprocess.run(["update-mime-database", d], capture_output=True, timeout=60)
    except Exception: pass
    cfg = os.path.join(home, ".config/mimeapps.list"); lines = open(cfg).read().splitlines() if os.path.exists(cfg) else []
    if "[Default Applications]" not in lines: lines.append("[Default Applications]")
    i = lines.index("[Default Applications]") + 1
    for a in APPS:
        if a["id"] != "pdf" and not any(l.startswith("application/x-minesword-%s=" % a["id"]) for l in lines):
            lines.insert(i, "application/x-minesword-%s=minesword-office.desktop;" % a["id"])
    os.makedirs(os.path.dirname(cfg), exist_ok=True); open(cfg, "w").write("\n".join(lines) + "\n")
    os.makedirs(os.path.dirname(marker), exist_ok=True); open(marker, "w").write("1"); return True
