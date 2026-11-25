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
        self.assertNotEqual(a, b); self.assertTrue(a.endswith("Report.mwdoc") and b.endswith("Report 2.mwdoc"))
        self.assertEqual(zipfile.ZipFile(a).namelist()[0], "mimetype")
        self.assertEqual(O.safe_name("a/b:c?"), "a_b_c_"); self.assertEqual(O.safe_name("  "), "Untitled")
    def test_blank_files_are_wellformed(self):
        for app in ("doc", "sheet", "slide", "draw", "math"):
            z = zipfile.ZipFile(__import__("io").BytesIO(O.blank_bytes(app)))
            self.assertEqual(z.read("mimetype").decode(), O.MIMES[app]); xml.dom.minidom.parseString(z.read("content.xml"))
        with self.assertRaises(ValueError): O.blank_bytes("base")
    def test_app_for_and_launch(self):
        self.assertEqual(O.app_for("/x/a.MWSHEET"), "sheet"); self.assertEqual(O.app_for("/x/a.docx"), "doc"); self.assertIsNone(O.app_for("/x/a.png"))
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
    def test_profile_tuning_keeps_existing(self):
        self.assertTrue(O.tune_profile(self.t)); self.assertFalse(O.tune_profile(self.t))
        xml.dom.minidom.parse(self.t + "/.config/libreoffice/4/user/registrymodifications.xcu")
    def test_register_user(self):
        h = tempfile.mkdtemp(); O.MIME_XML = C + "/usr/share/mime/packages/minesword-office.xml"
        self.assertTrue(O.register_user(h)); self.assertFalse(O.register_user(h))
        self.assertIn("application/x-minesword-doc=minesword-office.desktop;", open(h + "/.config/mimeapps.list").read())

class Integration(unittest.TestCase):
    def test_mime_xml_and_desktop(self):
        xml.dom.minidom.parse(C + "/usr/share/mime/packages/minesword-office.xml")
        d = tempfile.mkdtemp(); os.makedirs(d + "/packages"); shutil.copy(C + "/usr/share/mime/packages/minesword-office.xml", d + "/packages")
        if shutil.which("update-mime-database"):
            subprocess.run(["update-mime-database", d], check=True, capture_output=True)
            g = open(d + "/globs2").read()
            for a in O.APPS:
                if a["id"] != "pdf": self.assertIn("application/x-minesword-%s:*%s" % (a["id"], a["ext"]), g)
        s = open(C + "/usr/share/applications/minesword-office.desktop").read()
        for a in O.APPS:
            if a["id"] != "pdf": self.assertIn("application/x-minesword-" + a["id"], s)
        self.assertTrue(os.path.exists(C + "/usr/share/lmg/desktop-items/Minesword-Office.desktop"))
    @unittest.skipUnless(shutil.which("soffice"), "LibreOffice not installed here")
    def test_libreoffice_opens_blank_files(self):
        t = tempfile.mkdtemp(); out = t + "/out"
        for app in ("doc", "sheet"):
            p = O.new_project(app, "T", base=t)
            r = subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", out, p], capture_output=True, text=True, timeout=180, env=dict(os.environ, HOME=t))
            self.assertTrue(os.path.exists(out + "/T.pdf"), r.stdout + r.stderr); os.remove(out + "/T.pdf")

if __name__ == "__main__": unittest.main()
