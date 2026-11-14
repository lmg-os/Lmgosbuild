#!/usr/bin/python3
"""Minesword Services helper pieces that can be checked without a USB stick."""
import importlib.machinery, importlib.util, os, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
H = os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg/bin/lmg-helper")

def load():
    spec = importlib.util.spec_from_loader("lmg_helper", importlib.machinery.SourceFileLoader("lmg_helper", H))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

SFDISK = """Unpartitioned space /dev/sdb: 28.5 GiB, 30614208512 bytes, 59793376 sectors
Units: sectors of 1 * 512 = 512 bytes
Sector size (logical/physical): 512 bytes / 512 bytes

   Start      End  Sectors  Size
    2048     4095     2048    1M
 4325376 59793375 55468000 26.5G
"""

class T(unittest.TestCase):
    def test_free_space(self):
        m = load()
        self.assertEqual(m.parse_free_sectors(SFDISK), (4325376, 55468000))
        self.assertIsNone(m.parse_free_sectors("nothing here\n"))

    def test_commands_registered(self):
        m = load()
        for c in ("persist-create", "persist-remove", "usb-write", "boot-repair", "driver-install", "repos-enable", "firewall", "service-set"):
            self.assertIn(c, m.CMDS)
        self.assertEqual(set(m.DRIVER_SETS), {"nvidia", "amd", "intel", "wifi", "printer"})

    def test_protected_services(self):
        m = load()
        for u in ("lightdm.service", "NetworkManager.service", "lmg-sound.service", "systemd-logind.service"):
            self.assertTrue(any(u.lower().startswith(p) for p in m.SVC_LOCKED), u)

if __name__ == "__main__":
    unittest.main()
