import importlib.machinery, importlib.util, os, sys, unittest
p = os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg/bin/lmg-busycursor")
ld = importlib.machinery.SourceFileLoader("busy", p); spec = importlib.util.spec_from_loader("busy", ld); busy = importlib.util.module_from_spec(spec); ld.exec_module(busy)
NM = {1: "firefox", 2: "mate-calc", 3: "nm-applet", 4: "tray-thing"}.get


class T(unittest.TestCase):
    def test_flow(self):
        t = busy.Tracker(0)
        self.assertFalse(t.update(1, {10: 1}, set(), NM))                    # already here at start: ignored
        self.assertFalse(t.update(10, {10: 1, 11: 2}, set(), NM))            # inside the grace time: ignored
        self.assertTrue(t.update(30, {10: 1, 11: 2, 12: 1}, set(), NM))      # a user program, no window yet: loading cursor
        self.assertTrue(t.update(31, {10: 1, 11: 2, 12: 1}, set(), NM))
        self.assertFalse(t.update(32, {10: 1, 11: 2, 12: 1}, {12}, NM))      # its window came: arrow back
    def test_ignored_and_timeout(self):
        t = busy.Tracker(0); t.update(1, {}, set(), NM)
        self.assertFalse(t.update(40, {20: 3}, set(), NM))                   # in the ignore list
        self.assertTrue(t.update(41, {20: 3, 21: 4}, set(), NM))             # unknown program
        self.assertFalse(t.update(48, {20: 3, 21: 4}, set(), NM))            # never opened a window: arrow back, learnt
        self.assertFalse(t.update(60, {20: 3, 22: 4}, set(), NM))            # the same name next time: no flash
        t.update(61, {20: 3, 22: 4}, {22}, NM)                               # it did open a window this time: watched again
        self.assertTrue(t.update(70, {20: 3, 22: 4, 23: 4}, set(), NM))
    def test_exit_clears(self):
        t = busy.Tracker(0); t.update(1, {}, set(), NM)
        self.assertTrue(t.update(40, {30: 2}, set(), NM))
        self.assertFalse(t.update(41, {}, set(), NM))                        # the program died: cursor back


if __name__ == "__main__": unittest.main()
