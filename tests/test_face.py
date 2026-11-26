#!/usr/bin/python3
"""Face Lock: the decisions around the camera (pure functions), PAM patching, storage rights, camera list."""
import os, sys, tempfile, stat, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg")
sys.path.insert(0, LIB)
import face_lock as F

class Pure(unittest.TestCase):
    def test_cameras(self):
        c = F.parse_cameras([("/dev/video0", "Integrated Camera", "0", ":capture:"), ("/dev/video1", "Integrated Camera", "1", ":metadata:"),
                             ("/dev/video2", "Integrated IR Camera", "0", ""), ("/dev/video3", "Other", "1", "")])
        self.assertEqual([x["node"] for x in c], ["/dev/video0", "/dev/video2"]); self.assertTrue(c[1]["ir"]); self.assertFalse(c[0]["ir"])
    def test_pam(self):
        t = "#%PAM-1.0\nauth requisite pam_nologin.so\n@include common-auth\n@include common-account\n"
        on = F.patch_pam(t, True)
        self.assertEqual(on.count("lmg-face-lock"), 1); self.assertLess(on.index("lmg-face-lock"), on.index("pam_nologin"))
        self.assertEqual(F.patch_pam(on, True), on); self.assertEqual(F.patch_pam(on, False), t)
        self.assertIn("lmg-face-lock", F.patch_pam("@include common-account\n", True))
    def test_liveness(self):
        self.assertFalse(F.liveness_ok([(100, 100)] * 6, 100))                 # a still photo
        self.assertTrue(F.liveness_ok([(100, 100), (100.6, 100.2), (100.3, 100.5), (100.8, 100.1)], 100))
        self.assertFalse(F.liveness_ok([(0, 0), (300, 300), (0, 0), (300, 300)], 100))   # a different face each frame
        self.assertFalse(F.liveness_ok([(1, 1)], 100))
    def test_decide(self):
        self.assertTrue(F.decide([.6, .7, .5])); self.assertFalse(F.decide([.6, .2, .1, .3])); self.assertFalse(F.decide([.5]))
        self.assertTrue(F.decide([.6, .7, .5, .1]))                            # one bad frame is fine
    def test_cosine(self):
        self.assertAlmostEqual(F.cosine([1, 0], [1, 0]), 1); self.assertAlmostEqual(F.cosine([1, 0], [0, 1]), 0); self.assertEqual(F.cosine([0, 0], [1, 0]), 0)
        self.assertGreater(F.best_score([1, 0.1], [[0, 1], [1, 0]]), .9)
    def test_wanted(self):
        c = {"lock": True, "login": False}
        self.assertTrue(F.wanted(c, "xfce4-screensaver", True, True))
        self.assertFalse(F.wanted(c, "lightdm", True, True))                   # login switched off
        self.assertTrue(F.wanted(c, "xfce4-screensaver", True, False))         # password still works; scan is allowed after a start
        self.assertFalse(F.wanted(c, "xfce4-screensaver", False, True))        # no face stored
        for svc in ("sudo", "polkit-1", "su", "login"): self.assertFalse(F.wanted({"lock": True, "login": True}, svc, True, True), svc)

class Files(unittest.TestCase):
    def test_storage(self):
        d = tempfile.mkdtemp(); F.save_faces("a/../b", [[.1] * 128], d)
        self.assertTrue(F.enrolled("a/../b", d)); self.assertEqual(len(F.load_faces("a/../b", d)), 1)
        self.assertEqual(stat.S_IMODE(os.stat(F.user_file("a/../b", d)).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(F.user_file("x", d))).st_mode), 0o700)
        self.assertTrue(os.path.realpath(F.user_file("a/../b", d)).startswith(os.path.realpath(d)))
        F.delete_faces("a/../b", d); self.assertFalse(F.enrolled("a/../b", d)); self.assertEqual(F.load_faces("a/../b", d), [])
    def test_cfg(self):
        d = tempfile.mkdtemp(); self.assertEqual(F.load_cfg(d), {"lock": False, "login": False})
        F.save_cfg({"lock": True}, d); self.assertTrue(F.load_cfg(d)["lock"])
    def test_models_ready(self):
        d = tempfile.mkdtemp(); self.assertFalse(F.models_ready(d))
        for n in (F.DETECT, F.RECOGN): open(os.path.join(d, n), "wb").write(b"x" * 10)
        self.assertFalse(F.models_ready(d))                                    # an error page, not a model
    def test_scripts(self):
        for n in ("lmg-face-pam", "lmg-camera-watch"):
            compile(open(os.path.join(LIB, "bin", n)).read(), n, "exec")

if __name__ == "__main__": unittest.main()
