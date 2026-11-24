#!/usr/bin/python3
"""Automatic drivers for plugged-in devices: classification, print-queue decisions from real lpinfo/lpstat text, events, asking once."""
import os, sys, tempfile, time, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg")
sys.path.insert(0, LIB)
import device_drivers as D

LPINFO_V = """network socket
network beh
direct usb://HP/LaserJet%20P1102?serial=0000000QE2KF0ZP1
direct usb://EPSON/L3150%20Series?serial=583359304B3032
direct usb://Brother/HL-L2350DW%20series?serial=U63878F5N109731
file cups-brf:/
"""
LPINFO_M = """drv:///hpcups.drv/hp-laserjet_p1102.ppd HP LaserJet P1102, hpcups 3.23.12
drv:///hpcups.drv/hp-laserjet_p1005.ppd HP LaserJet P1005, hpcups 3.23.12
foomatic-db-compressed-ppds:0/ppd/foomatic-ppds/HP/HP-LaserJet_P1102-Postscript.ppd.gz HP LaserJet P1102 Foomatic/Postscript
drv:///sample.drv/generic.ppd Generic PostScript Printer
brlaser.drv/brl-hl-l2350dw.ppd Brother HL-L2350DW series, using brlaser v6
epson-inkjet-printer-escpr/Epson-L3150_Series-epson-escpr-en.ppd Epson L3150 Series, Epson Inkjet Printer Driver (ESC/P-R)
"""
LPSTAT_V = "device for HP_LaserJet_P1102: usb://HP/LaserJet%20P1102?serial=0000000QE2KF0ZP1\n"

class T(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(D.classify(":070102:070103:"), "printer"); self.assertEqual(D.classify(":060101:"), "scanner")
        self.assertEqual(D.classify(":e00101:e00101:"), "bluetooth"); self.assertEqual(D.classify(":ff0000:", "802.11n WLAN Adapter"), "wifi")
        self.assertEqual(D.classify(":030101:"), "other"); self.assertEqual(D.classify("", ""), "other")
    def test_new_printers_skip_configured(self):
        names = [p[2] for p in D.new_printers(LPINFO_V, LPSTAT_V)]
        self.assertEqual(names, ["L3150 Series", "HL-L2350DW series"])
    def test_best_ppd(self):
        self.assertEqual(D.best_ppd("HP", "LaserJet P1102", LPINFO_M), "drv:///hpcups.drv/hp-laserjet_p1102.ppd")
        self.assertIn("brl-hl-l2350dw", D.best_ppd("Brother", "HL-L2350DW series", LPINFO_M))
        self.assertIn("L3150", D.best_ppd("EPSON", "L3150 Series", LPINFO_M))
        self.assertIsNone(D.best_ppd("Pantum", "P2500W", LPINFO_M))
    def test_plan(self):
        self.assertEqual(D.plan_printer("HP", "LaserJet P1102", LPINFO_M, set())["action"], "queue")
        p = D.plan_printer("Canon", "PIXMA G3411", LPINFO_M, set(), available={"printer-driver-gutenprint"})
        self.assertEqual((p["action"], p["packages"]), ("download", ["printer-driver-gutenprint"]))
        self.assertEqual(D.plan_printer("Canon", "PIXMA G3411", LPINFO_M, {"printer-driver-gutenprint"}, available={"printer-driver-gutenprint"})["action"], "generic")
        self.assertEqual(D.plan_printer("NoName", "X1", LPINFO_M, set())["action"], "generic")
    def test_firmware(self):
        self.assertEqual(D.plan_usb_firmware("wifi", "0bda", set())["packages"], ["firmware-realtek"])
        self.assertEqual(D.plan_usb_firmware("wifi", "0bda", {"firmware-realtek"})["action"], "none")
        self.assertEqual(D.plan_usb_firmware("printer", "0bda", set())["action"], "none")
    def test_names(self):
        self.assertEqual(D.queue_name("HP", "LaserJet P1102"), "HP_LaserJet_P1102"); self.assertTrue(D.queue_name("", "").startswith("Printer"))
    def test_events_and_ask_once(self):
        d = tempfile.mkdtemp(); ev = D.write_event({"kind": "printer", "name": "Canon G3411", "key": "printer:canon:g3411", "action": "download", "packages": ["x"]}, d)
        self.assertEqual(D.read_events(d)[0]["id"], ev["id"]); self.assertEqual(oct(os.stat(os.path.join(d, ev["id"] + ".json")).st_mode & 0o777), "0o644")
        self.assertTrue(D.should_ask(ev, set())); self.assertFalse(D.should_ask(ev, {"printer:canon:g3411"}))
        self.assertFalse(D.should_ask(dict(ev, time=time.time() - 7200), set())); self.assertFalse(D.should_ask(dict(ev, action="queue"), set()))
        for i in range(40): D.write_event({"name": "n%d" % i, "key": str(i), "action": "queue"}, d); time.sleep(0.002)
        self.assertLessEqual(len(D.read_events(d)), 30)
    def test_files(self):
        rules = open(os.path.join(HERE, "..", "config/includes.chroot_after_packages/etc/udev/rules.d/90-lmg-device.rules")).read()
        self.assertIn("lmg-device-event", rules)
        for n in ("lmg-device-event", "lmg-device-notify"): compile(open(os.path.join(LIB, "bin", n)).read(), n, "exec")
        h = open(os.path.join(HERE, "..", "config/hooks/live/0160-lmg-printing.hook.chroot")).read(); self.assertIn("ipp-usb", h)

if __name__ == "__main__": unittest.main()
