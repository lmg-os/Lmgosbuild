#!/usr/bin/python3
"""The post-update check must accept packages installed for two architectures (libc6 amd64 + i386), which broke real upgrades and rolled them back."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import lmgupdate as U
class V(unittest.TestCase):
    def test_single(self): self.assertTrue(U.version_ok("2.41-12+deb13u5|ii ", "2.41-12+deb13u5"))
    def test_two_arches(self): self.assertTrue(U.version_ok("2.41-12+deb13u5|ii 2.41-12+deb13u5|ii ", "2.41-12+deb13u5"))   # the real log: both lines on one string
    def test_two_lines(self): self.assertTrue(U.version_ok("2.41-12+deb13u5|ii \n2.41-12+deb13u5|ii \n", "2.41-12+deb13u5"))
    def test_bad(self):
        self.assertFalse(U.version_ok("", "1")); self.assertFalse(U.version_ok("1|iU ", "1")); self.assertFalse(U.version_ok("0.9|ii ", "1")); self.assertFalse(U.version_ok("1|ii 1|rc ", "1"))
if __name__ == "__main__": unittest.main()
