import sys, os, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import taskbar_lib as T
class TB(unittest.TestCase):
    def test_default(self):
        c = T.normalize(None); self.assertEqual(T.plugin_ids(c), T.ORDER)
    def test_hide(self):
        c = T.normalize({"launchers": False, "tray": False}); ids = T.plugin_ids(c)
        for i in (2, 3, 4, 5, 15, 9): self.assertNotIn(i, ids)
        self.assertIn(7, ids); self.assertIn(12, ids)
    def test_bad_values(self):
        c = T.normalize({"grouping": "x", "autohide": 9, "labels": "junk"}); self.assertEqual(c["grouping"], "never"); self.assertEqual(c["autohide"], "never")
    def test_clock_fmt(self):
        self.assertEqual(T.clock_formats(T.normalize({"clock24": False, "clock_seconds": True}))[0], "%I:%M:%S %p")
        self.assertEqual(T.clock_formats(T.normalize({}))[0], "%H:%M")
    def test_plan(self):
        p = {k: v for k, t, v in T.plan({"labels": True, "clock_date": False})}
        self.assertTrue(p["/plugins/plugin-7/show-labels"]); self.assertEqual(p["/plugins/plugin-12/digital-layout"], 1)
if __name__ == "__main__": unittest.main()
