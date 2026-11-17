import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import wine_drives as W


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.pre = self.d + "/wine"; os.makedirs(self.pre + "/dosdevices"); os.makedirs(self.pre + "/drive_c")
        os.symlink("../drive_c", self.pre + "/dosdevices/c:"); os.symlink("/", self.pre + "/dosdevices/z:")
        self.data = self.d + "/media/data"; os.makedirs(self.data); open(self.data + "/file.txt", "w").write("x")

    def test_mounts_parse(self):
        t = "/dev/sda1 /media/nik/Data ntfs3 rw 0 0\n/dev/sda2 / ext4 rw 0 0\ntmpfs /run/user/1000 tmpfs rw 0 0\n/dev/sdb1 /run/media/nik/USB\\040STICK vfat rw 0 0\n"
        self.assertEqual(W.mounts(t), ["/media/nik/Data", "/run/media/nik/USB STICK"])

    def test_new_disk_gets_a_letter(self):
        r = W.sync(self.pre, [self.data], is_mount=lambda p: p == self.data)
        self.assertEqual(r, {"e": self.data}); self.assertTrue(os.path.islink(self.pre + "/dosdevices/e:"))
        self.assertEqual(W.sync(self.pre, [self.data], is_mount=lambda p: p == self.data), {"e": self.data})   # nothing changes the second time

    def test_empty_d_is_removed_but_real_one_kept(self):
        empty = self.d + "/empty"; os.makedirs(empty); os.symlink(empty, self.pre + "/dosdevices/d:")
        mine = self.d + "/mine"; os.makedirs(mine); open(mine + "/a", "w").write("x"); os.symlink(mine, self.pre + "/dosdevices/f:")
        W.sync(self.pre, [], is_mount=lambda p: False)
        self.assertFalse(os.path.lexists(self.pre + "/dosdevices/d:")); self.assertTrue(os.path.islink(self.pre + "/dosdevices/f:"))

    def test_no_prefix_no_crash(self):
        self.assertEqual(W.sync(self.d + "/nothing", []), {})


if __name__ == "__main__": unittest.main()
