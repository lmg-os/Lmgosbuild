import sys, os, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import services_extra as X
class T(unittest.TestCase):
    def test_startup(self):
        with tempfile.TemporaryDirectory() as d:
            sysd, usr = os.path.join(d, "s"), os.path.join(d, "u"); os.makedirs(sysd)
            open(sysd + "/a.desktop", "w").write("[Desktop Entry]\nName=Alpha\nExec=a\n"); open(sysd + "/g.desktop", "w").write("[Desktop Entry]\nName=Gn\nOnlyShowIn=GNOME;\nExec=g\n")
            e = X.startup_entries(usr, sysd); self.assertEqual([x[0] for x in e], ["a.desktop"]); self.assertTrue(e[0][2])
            self.assertTrue(X.set_startup("a.desktop", False, usr, sysd)); self.assertFalse(X.startup_entries(usr, sysd)[0][2])
            self.assertTrue(os.path.exists(sysd + "/a.desktop")); self.assertNotIn("Hidden", open(sysd + "/a.desktop").read())
            X.set_startup("a.desktop", True, usr, sysd); self.assertTrue(X.startup_entries(usr, sysd)[0][2])
            self.assertFalse(X.set_startup("../x.desktop", False, usr, sysd))
    def test_big(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(d + "/big"); open(d + "/big/f", "wb").write(b"x" * 5000); open(d + "/small", "wb").write(b"x" * 10)
            r = X.big_items(d); self.assertEqual(os.path.basename(r[0][1]), "big"); self.assertEqual(r[0][0], 5000)
    def test_health(self):
        f = X.health_facts(); self.assertTrue(any(l[2] in ("ok", "warn", "bad") for l in f)); self.assertGreaterEqual(len(f), 3)
    def test_human(self): self.assertEqual(X.human(2048), "2.0 KB")
if __name__ == "__main__": unittest.main()
