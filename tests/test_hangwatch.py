import importlib.machinery, importlib.util, os, unittest
p = os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg/bin/lmg-hangwatch")
ld = importlib.machinery.SourceFileLoader("hang", p); spec = importlib.util.spec_from_loader("hang", ld); hang = importlib.util.module_from_spec(spec); ld.exec_module(hang)
BIG = hang.PILE + 1


class T(unittest.TestCase):
    def test_hang_after_time(self):
        j = hang.Judge()
        self.assertIsNone(j.feed(0, 5, BIG)); self.assertIsNone(j.feed(3, 5, BIG))
        self.assertEqual(j.feed(11, 5, BIG), "hang")
        self.assertIsNone(j.feed(8, 5, BIG))                 # asked once
        self.assertEqual(j.feed(9, 5, 0), "ok")              # woke up
    def test_busy_but_alive(self):
        j = hang.Judge()
        self.assertIsNone(j.feed(0, 5, BIG)); self.assertIsNone(j.feed(2, 5, 0)); self.assertIsNone(j.feed(11, 5, BIG))   # pile went away: timer restarts
    def test_other_window_resets(self):
        j = hang.Judge(); j.feed(0, 5, BIG)
        self.assertIsNone(j.feed(11, 6, BIG))                 # another program in front: not judged on the old time
    def test_wait_is_final(self):
        j = hang.Judge(); j.feed(0, 5, BIG); self.assertEqual(j.feed(11, 5, BIG), "hang"); j.waited(5); j.feed(8, 5, 0)
        j.feed(9, 5, BIG); self.assertIsNone(j.feed(40, 5, BIG))
    def test_parse(self):
        t = 'u_str ESTAB 20000 0 @/tmp/.X11-unix/X0 123 * 456 users:(("app",pid=77,fd=5))\nu_str ESTAB 0 0 /run/dbus 1 * 2 users:(("app",pid=77,fd=6))\n'
        self.assertEqual(hang.parse_ss(t), {77: 20000})


if __name__ == "__main__": unittest.main()
