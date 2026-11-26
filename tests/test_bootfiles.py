#!/usr/bin/python3
"""After a repair the computer must really be able to start: kernel, a real initramfs and a boot menu that lists them. Run against a fake system folder."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import lmgupgrade as G
G.LOG = tempfile.mkdtemp() + "/log"
V = "6.12.118+deb13-amd64"

class Boot(unittest.TestCase):
    def setUp(self):
        self.r = tempfile.mkdtemp(); os.makedirs(self.r + "/lib/modules/" + V); open(self.r + "/lib/modules/" + V + "/modules.dep", "w").write("x"); os.makedirs(self.r + "/boot/grub")
        self.initramfs_works = True; self.grub_works = True; self.calls = []
        def fake(cmd, root=None, timeout=900):
            self.calls.append(cmd[0]); b = os.path.join(self.r, "boot")
            if cmd[0] in ("update-initramfs", "mkinitramfs") and self.initramfs_works and cmd[0] == "update-initramfs": open(b + "/initrd.img-" + V, "wb").write(b"\0" * (3 * 2**20))
            if cmd[0] in ("update-grub", "grub-mkconfig") and self.grub_works: open(b + "/grub/grub.cfg", "w").write("linux /boot/vmlinuz-%s\ninitrd /boot/initrd.img-%s\n" % (V, V))
            return 0
        G._run = fake
    def kernel(self): open(self.r + "/boot/vmlinuz-" + V, "wb").write(b"\0" * (3 * 2**20))
    def test_ok(self):
        self.kernel(); rep = []; self.assertTrue(G.boot_files(self.r, report=rep, strict=True)); self.assertEqual(rep, [])
        self.assertIn("MODULES=most", open(self.r + "/etc/initramfs-tools/conf.d/lmg-modules").read())
    def test_broken_initrd_is_replaced(self):
        self.kernel(); open(self.r + "/boot/initrd.img-" + V, "wb").write(b"junk"); self.assertTrue(G.boot_files(self.r, strict=True)); self.assertGreater(os.path.getsize(self.r + "/boot/initrd.img-" + V), 2**20)
    def test_missing_kernel_is_reported(self):
        rep = []; G._live_kernel_for = lambda v: None; self.assertFalse(G.boot_files(self.r, report=rep, strict=True)); self.assertIn("missing", rep[0])
    def test_missing_kernel_comes_back_from_the_usb_stick(self):
        src = tempfile.mkdtemp() + "/vmlinuz"; open(src, "wb").write(b"\0" * (3 * 2**20)); G._live_kernel_for = lambda v: src
        self.assertTrue(G.boot_files(self.r, strict=True)); self.assertTrue(os.path.exists(self.r + "/boot/vmlinuz-" + V))
    def test_initramfs_failure_is_not_ok(self):
        self.kernel(); self.initramfs_works = False; rep = []; self.assertFalse(G.boot_files(self.r, report=rep, strict=True)); self.assertIn("mkinitramfs", self.calls); self.assertTrue(any("initramfs" in x for x in rep))
    def test_stale_boot_menu_is_not_ok_when_strict(self):
        self.kernel(); self.grub_works = False; self.assertFalse(G.boot_files(self.r, strict=True)); self.assertTrue(G.boot_files(self.r, strict=False))

if __name__ == "__main__": unittest.main()
