#!/usr/bin/python3
"""Minesword Office: apps table, project files, recents, apt progress, file types, and (when LibreOffice is here) that the blank files really open."""
import os, shutil, subprocess, sys, tempfile, unittest, zipfile, xml.dom.minidom
HERE = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(HERE, "..", "config/includes.chroot_after_packages")
sys.path.insert(0, C + "/usr/lib/lmg/office")
import office_core as O

class Core(unittest.TestCase):
    def setUp(self): self.t = tempfile.mkdtemp(); self.rec = self.t + "/recent.json"
    def test_apps(self):
        self.assertGreaterEqual(len(O.APPS), 7); self.assertEqual(len({a["ext"] for a in O.APPS}), len(O.APPS))
        for a in O.APPS: self.assertTrue(os.path.exists(C + "/usr/share/icons/hicolor/scalable/apps/minesword-office-%s.svg" % a["id"]))
    def test_new_project_never_overwrites(self):
        a = O.new_project("doc", "Report", base=self.t); b = O.new_project("doc", "Report", base=self.t)
        self.assertNotEqual(a, b); self.assertTrue(a.endswith("Report.docx") and b.endswith("Report 2.docx"))
        zipfile.ZipFile(a).testzip()
        self.assertEqual(O.safe_name("a/b:c?"), "abc"); self.assertEqual(O.safe_name("گزارش ۱۴۰۵"), "گزارش ۱۴۰۵"); self.assertEqual(O.safe_name("报告"), "报告"); self.assertEqual(O.safe_name("  "), "Untitled")
    def test_blank_files_are_valid_public_formats(self):
        try: import docx, openpyxl, pptx
        except ImportError: self.skipTest("python-docx/openpyxl/python-pptx not installed here")
        for rtl in (False, True):
            d = tempfile.mkdtemp(); docx.Document(O.new_project("doc", "a", d, rtl)); self.assertEqual(openpyxl.load_workbook(O.new_project("sheet", "a", d, rtl)).sheetnames, ["Sheet1"])
        self.assertEqual(len(pptx.Presentation(O.new_project("slide", "a", d)).slides), 1)
        for app in ("draw", "math"): z = zipfile.ZipFile(__import__("io").BytesIO(O.blank_bytes(app))); self.assertTrue(z.read("mimetype").startswith(b"application/vnd.oasis")); xml.dom.minidom.parseString(z.read("content.xml"))
        with self.assertRaises(ValueError): O.blank_bytes("base")
        self.assertIn(b"<w:bidi/>", zipfile.ZipFile(O.new_project("doc", "r", d, True)).read("word/document.xml"))
    def test_app_for_and_launch(self):
        self.assertEqual(O.app_for("/x/a.XLSX"), "sheet"); self.assertEqual(O.app_for("/x/a.docx"), "doc"); self.assertEqual(O.app_for("/x/a.mwdoc"), None); self.assertIsNone(O.app_for("/x/a.png"))
        self.assertIn("--infilter=draw_pdf_import", O.launch_cmd("/x/a.pdf")); self.assertEqual(O.launch_cmd(None, "base")[-1], "--base")
    def test_recent_and_projects(self):
        p = O.new_project("sheet", "Budget", base=self.t); q = O.new_project("slide", "Talk", base=self.t)
        O.add_recent(p, self.rec); O.add_recent(q, self.rec); O.add_recent(p, self.rec)
        self.assertEqual([i["path"] for i in O.load_recent(self.rec)], [p, q])
        self.assertEqual([i["app"] for i in O.projects("slide", self.rec, self.t)], ["slide"])
        os.remove(q); self.assertEqual(len(O.load_recent(self.rec)), 1)              # deleted files disappear from the list
        r = O.new_project("doc", "Found", base=self.t)                                  # files in the folder appear even if never opened from the hub
        self.assertIn(r, [i["path"] for i in O.projects(None, self.rec, self.t)])
        open(self.rec, "w").write("garbage"); self.assertEqual(O.load_recent(self.rec), [])
    def test_ago(self):
        self.assertEqual(O.ago(100, 130), "just now"); self.assertEqual(O.ago(0, 7200), "2 hours ago"); self.assertEqual(O.ago(0, 86400), "1 day ago")
    def test_apt_progress(self):
        s = {}
        self.assertEqual(O.parse_apt_status("dlstatus:1:50.0:Downloading", s)[0], 30)
        self.assertEqual(O.parse_apt_status("pmstatus:libreoffice-core:50.0:Unpacking libreoffice-core", s), (80, "Unpacking libreoffice-core"))
        self.assertIsNone(O.parse_apt_status("garbage", s)); self.assertIsNone(O.parse_apt_status("dlstatus:x", s))
        self.assertLessEqual(O.parse_apt_status("dlstatus:1:100:x", s)[0], 60)
    def test_profile_tuning_merges_once(self):
        self.assertTrue(O.tune_profile(self.t)); self.assertFalse(O.tune_profile(self.t)); f = self.t + "/.config/libreoffice/4/user/registrymodifications.xcu"
        xml.dom.minidom.parse(f); self.assertIn("Vazirmatn", open(f).read())
        h = tempfile.mkdtemp(); os.makedirs(h + "/.config/libreoffice/4/user"); g = h + "/.config/libreoffice/4/user/registrymodifications.xcu"
        open(g, "w").write(O.REG_HEAD + '<item oor:path="/x"><prop oor:name="Mine" oor:op="fuse"><value>1</value></prop></item>\n</oor:items>')
        self.assertTrue(O.tune_profile(h)); xml.dom.minidom.parse(g); self.assertIn("Mine", open(g).read()); self.assertIn("CTLFont", open(g).read())
    def test_register_user(self):
        h = tempfile.mkdtemp(); self.assertTrue(O.register_user(h)); self.assertFalse(O.register_user(h))
        s = open(h + "/.config/mimeapps.list").read(); self.assertIn("wordprocessingml.document=minesword-office.desktop;", s); self.assertNotIn("application/pdf=", s)

class Integration(unittest.TestCase):
    def test_desktop_files_and_defaults(self):
        s = open(C + "/usr/share/applications/minesword-office.desktop").read(); m = open(C + "/etc/xdg/mimeapps.list").read()
        for mt in O.MIMES_OPEN: self.assertIn(mt, s); self.assertIn(mt + "=minesword-office.desktop;", m)
        self.assertNotIn("application/pdf=minesword", m)             # opening every PDF in an editor would be rude
        self.assertTrue(os.path.exists(C + "/usr/share/lmg/desktop-items/Minesword-Office.desktop")); self.assertFalse(os.path.exists(C + "/usr/share/mime/packages/minesword-office.xml"))
    @unittest.skipUnless(shutil.which("soffice"), "LibreOffice not installed here")
    def test_libreoffice_opens_blank_files(self):
        t = tempfile.mkdtemp(); out = t + "/out"
        for app in ("doc", "sheet", "slide", "draw"):
            p = O.new_project(app, "T", base=t)
            r = subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", out, p], capture_output=True, text=True, timeout=180, env=dict(os.environ, HOME=t))
            self.assertTrue(os.path.exists(out + "/T.pdf"), r.stdout + r.stderr); os.remove(out + "/T.pdf")

if __name__ == "__main__": unittest.main()
