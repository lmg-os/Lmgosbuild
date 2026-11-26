#!/usr/bin/python3
"""Windows drives left 'dirty': the flag is read straight from a real NTFS image made by mkntfs, set the way Windows sets it, and cleared by the real ntfsfix."""
import os, shutil, struct, subprocess, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import ntfs_assist as N

@unittest.skipUnless(shutil.which("mkntfs") and shutil.which("ntfsfix"), "ntfs-3g tools not installed here")
class Real(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.img = self.d + "/v.img"
        subprocess.run(["truncate", "-s", "24M", self.img], check=True); subprocess.run(["mkntfs", "-F", "-Q", "-q", self.img], check=True, capture_output=True)
    def test_clean_then_dirty_then_fixed(self):
        r = N.volume_dirty(self.img); self.assertIsNotNone(r); self.assertFalse(r[0])
        with open(self.img, "r+b") as f:                                   # what Windows does when it does not close the drive properly
            f.seek(r[1]); v = struct.unpack("<H", f.read(2))[0]; f.seek(r[1]); f.write(struct.pack("<H", v | 1))
        r2 = N.volume_dirty(self.img); self.assertTrue(r2[0]); self.assertEqual(r2[1], r[1])
        subprocess.run(["ntfsfix", "-d", self.img], check=True, capture_output=True)
        self.assertFalse(N.volume_dirty(self.img)[0])
    def test_not_ntfs(self):
        open(self.d + "/x", "wb").write(b"\0" * 4096); self.assertIsNone(N.volume_dirty(self.d + "/x")); self.assertIsNone(N.volume_dirty(self.d + "/missing"))

class Hib(unittest.TestCase):
    def test_marker(self):
        d = tempfile.mkdtemp(); self.assertFalse(N.hibernated(d))
        open(d + "/hiberfil.sys", "wb").write(b"hibr" + b"\0" * 100); self.assertTrue(N.hibernated(d))
        open(d + "/Hiberfil.sys", "wb").write(b"\0\0\0\0" + b"\0" * 100) if False else None
        os.remove(d + "/hiberfil.sys"); open(d + "/HIBERFIL.SYS", "wb").write(b"\0\0\0\0"); self.assertFalse(N.hibernated(d))
    def test_repair_refuses_unknown_device(self):
        N.ntfs_partitions = lambda: []; self.assertFalse(N.repair("/dev/sda1")[0])

if __name__ == "__main__": unittest.main()
