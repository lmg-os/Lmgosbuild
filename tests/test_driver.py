import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import lmgdriver as D

HD6310 = """00:01.0 VGA compatible controller [0300]: Advanced Micro Devices, Inc. [AMD/ATI] Wrestler [Radeon HD 6310] [1002:9802]
\tSubsystem: Foo [1234:5678]
\tKernel driver in use: radeon
02:00.0 Network controller [0280]: Qualcomm Atheros AR9285 Wireless Network Adapter (PCI-Express) [168c:002b] (rev 01)
\tKernel driver in use: ath9k
00:14.2 Audio device [0403]: Advanced Micro Devices, Inc. [AMD] FCH Azalia Controller [1022:780d]
"""
UHD600 = """00:02.0 VGA compatible controller [0300]: Intel Corporation GeminiLake [UHD Graphics 600] [8086:3185] (rev 06)
\tKernel driver in use: i915
00:0e.0 Audio device [0403]: Intel Corporation Celeron/Pentium Silver Processor High Definition Audio [8086:3198] (rev 06)
00:0c.0 Network controller [0280]: Intel Corporation Wireless 3165 [8086:3165] (rev 81)
"""


class T(unittest.TestCase):
    def test_old_amd_has_no_vulkan(self):
        hw = D.detect(HD6310, "", True, True, "")
        self.assertEqual(hw["gpus"][0]["vendor"], "amd"); self.assertFalse(hw["gpus"][0]["vulkan"])
        g = [i for i in D.items(hw) if i["id"] == "gaming"][0]
        self.assertFalse(g["gpu_vulkan"]); self.assertIn("libgl1-mesa-dri:i386", g["pkgs"])
        self.assertNotIn("dxvk", g["pkgs"]); self.assertIn("wine32:i386", g["pkgs"])
        self.assertTrue(any(i["id"] == "wifi-168c" for i in D.items(hw)))
    def test_intel_gets_dxvk(self):
        hw = D.detect(UHD600, "", True, True, "")
        self.assertTrue(hw["gpus"][0]["vulkan"]); self.assertTrue(hw["audio_intel"])
        g = [i for i in D.items(hw) if i["id"] == "gaming"][0]
        self.assertIn("dxvk", g["pkgs"]); self.assertIn("mesa-vulkan-drivers:i386", g["pkgs"])
        ids = [i["id"] for i in D.items(hw)]
        self.assertIn("audio-sof", ids); self.assertIn("wifi-8086", ids); self.assertIn("gpu-intel", ids)
    def test_no_wine_no_wine32(self):
        hw = D.detect(UHD600, "", False, False, "")
        g = [i for i in D.items(hw) if i["id"] == "gaming"][0]
        self.assertNotIn("wine32:i386", g["pkgs"])
    def test_resolve_filters(self):
        hw = D.detect(UHD600, "", False, True, "")
        its = D.resolve(D.items(hw), installed=lambda p: p in ("gamemode", "vulkan-tools"), available=lambda p: p != "dxvk-wine32")
        g = [i for i in its if i["id"] == "gaming"][0]
        self.assertNotIn("gamemode", g["pkgs"]); self.assertNotIn("dxvk-wine32", g["pkgs"]); self.assertIn("mangohud", g["pkgs"])
    def test_everything_installed_gives_nothing(self):
        hw = D.detect(UHD600, "", False, True, "")
        self.assertEqual(D.resolve(D.items(hw), lambda p: True, lambda p: True), [])
    def test_old_intel_no_vulkan(self):
        old_intel = "00:02.0 VGA compatible controller [0300]: Intel Corporation 2nd Generation Core Processor Family Integrated Graphics Controller [8086:0116]\n\tKernel driver in use: i915\n"
        hw = D.detect(old_intel, "", True, True, "")
        self.assertFalse(hw["gpus"][0]["vulkan"])      # Sandy Bridge: no Vulkan, so no DXVK


if __name__ == "__main__": unittest.main()
