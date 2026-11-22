#!/usr/bin/python3
"""Game engine: hardware tiers from samples of real machines, graphics API detection, layered profiles; plus the upgrade-offer decision."""
import json, os, sys, tempfile, unittest, time
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg")
PROF = os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/share/lmg/games/profiles.json")
sys.path.insert(0, LIB); os.environ.setdefault("LMG_LOG", tempfile.mkdtemp() + "/log")
import game_hw as H, game_profiles as G, recovery_offer as O

def cpu(name, n, avx2=False):
    return "".join("processor : %d\nmodel name : %s\nphysical id : 0\ncore id : %d\nflags : fpu %s\n\n" % (i, name, i, "avx2" if avx2 else "") for i in range(n))
def pci(s): return s
MACHINES = [
 ("Celeron N4000 / UHD 600 / 4 GB", cpu("Intel(R) Celeron(R) N4000 CPU @ 1.10GHz", 2), "00:02.0 VGA compatible controller [0300]: Intel Corporation GeminiLake [UHD Graphics 600] [8086:3185]", 3900000, "ultralow"),
 ("Core 2 Duo / GMA / 2 GB", cpu("Intel(R) Core(TM)2 CPU 6300 @ 1.86GHz", 2), "00:02.0 VGA compatible controller [0300]: Intel Corporation 82945G/GZ Integrated Graphics Controller [8086:2772]", 2000000, "ultralow"),
 ("i5 laptop / HD 620 / 8 GB", cpu("Intel(R) Core(TM) i5-8250U CPU @ 1.60GHz", 4, True), "00:02.0 VGA compatible controller [0300]: Intel Corporation UHD Graphics 620 [8086:5917]", 7900000, "low"),
 ("Ryzen 5 / RX 580 / 16 GB", cpu("AMD Ryzen 5 3600 6-Core Processor", 6, True), "26:00.0 VGA compatible controller [0300]: Advanced Micro Devices, Inc. [AMD/ATI] Ellesmere [Radeon RX 570/580] [1002:67df]", 16000000, "mid"),
 ("i7 / RTX 3070 / 32 GB", cpu("Intel(R) Core(TM) i7-12700K", 12, True), "01:00.0 VGA compatible controller [0300]: NVIDIA Corporation GA104 [GeForce RTX 3070] [10de:2484]", 32000000, "high"),
 ("VM", cpu("QEMU Virtual CPU", 2), "00:02.0 VGA compatible controller [0300]: Red Hat, Inc. Virtio GPU [1af4:1050]", 4000000, "ultralow"),
]

class Hw(unittest.TestCase):
    def test_machines(self):
        for name, c, p, mem, want in MACHINES:
            got = H.classify(c, p, "MemTotal: %d kB" % mem)["tier"]
            self.assertEqual(got, want, name)
    def test_hybrid_uses_best_gpu(self):
        r = H.classify(cpu("Intel(R) Core(TM) i7-9750H", 6, True), "00:02.0 VGA [0300]: Intel Corporation UHD Graphics 630 [8086:3e9b]\n01:00.0 3D controller [0302]: NVIDIA Corporation TU117M [GeForce GTX 1650 Mobile] [10de:1f91]", "MemTotal: 16000000 kB")
        self.assertTrue(r["hybrid"]); self.assertEqual(r["gpu"]["vendor"], "nvidia")

class Plan(unittest.TestCase):
    P = json.load(open(PROF))
    HW = H.classify(MACHINES[0][1], MACHINES[0][2], "MemTotal: 3900000 kB")
    def test_api_detect(self):
        self.assertEqual(G.detect_api(b"..D3D9.DLL.."), "d3d9"); self.assertEqual(G.detect_api(b"d3d11.dll d3d9.dll"), "d3d11"); self.assertEqual(G.detect_api(b"nothing"), "unknown")
    def test_laa_flag(self):
        pe = bytearray(0x200); pe[0x3c] = 0x80; pe[0x80 + 22] = 0x22
        self.assertTrue(G.is_large_address_aware(bytes(pe))); pe[0x80 + 22] = 0x02; self.assertFalse(G.is_large_address_aware(bytes(pe)))
    def test_farcry2_on_celeron(self):
        p = G.plan("/g/FarCry2.exe", self.HW, b"d3d9.dll", profiles=self.P, userdir="/nonexistent", screen=(1366, 768), have_gamescope=True)
        self.assertEqual((p["name"], p["api"], p["tier"]), ("Far Cry 2", "d3d9", "ultralow"))
        self.assertTrue(p["suspend_compositor"] and p["cpu_boost"] and p["gpu_boost"])
        self.assertEqual(p["gamescope"][:5], ["gamescope", "-W", "1366", "-H", "768"]); self.assertIn("1024", p["gamescope"])
        self.assertEqual(p["env"]["WINEESYNC"], "1"); self.assertIn("d3d9.maxFrameLatency = 1", p["env"]["DXVK_CONFIG"])
        self.assertEqual(p["env"]["DXVK_CONFIG"].count("dxvk.numCompilerThreads"), 1)
    def test_no_gamescope_no_wrap(self):
        p = G.plan("/g/a.exe", self.HW, b"d3d9.dll", profiles=self.P, userdir="/nonexistent", screen=(1366, 768), have_gamescope=False)
        self.assertEqual(p["gamescope"], [])
    def test_user_file_wins(self):
        d = tempfile.mkdtemp(); json.dump({"scale": 1.0, "suspend_compositor": False}, open(d + "/farcry2.exe.json", "w"))
        p = G.plan("/g/FarCry2.exe", self.HW, b"", profiles=self.P, userdir=d, screen=(1366, 768), have_gamescope=True)
        self.assertEqual(p["gamescope"], []); self.assertFalse(p["suspend_compositor"])
    def test_high_tier_untouched(self):
        hw = H.classify(MACHINES[4][1], MACHINES[4][2], "MemTotal: 32000000 kB")
        p = G.plan("/g/b.exe", hw, b"d3d11.dll", profiles=self.P, userdir="/nonexistent", screen=(1920, 1080), have_gamescope=True)
        self.assertEqual(p["gamescope"], []); self.assertFalse(p["suspend_compositor"] or p["cpu_boost"])

class Offer(unittest.TestCase):
    def test_rules(self):
        now = time.time(); G4 = 5 << 30
        self.assertTrue(O.should_offer(now, G4, True, False, {}, False))
        self.assertFalse(O.should_offer(now, G4, True, False, {}, True))
        self.assertFalse(O.should_offer(now, G4, True, True, {}, False))
        self.assertFalse(O.should_offer(now, G4, True, False, {"never": True}, False))
        self.assertFalse(O.should_offer(now, G4, True, False, {"later": now + 99}, False))
        self.assertFalse(O.should_offer(now, 1 << 30, True, False, {}, False))
        self.assertFalse(O.should_offer(now, G4, False, False, {}, False))

if __name__ == "__main__": unittest.main()
