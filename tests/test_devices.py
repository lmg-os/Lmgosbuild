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
    def test_firmware_from_log(self):
        log = ("iwlwifi 0000:02:00.0: Direct firmware load for iwlwifi-cc-a0-77.ucode failed with error -2\n"
               "rtw_8821ce 0000:03:00.0: Direct firmware load for rtw88/rtw8821c_fw.bin failed with error -2\n"
               "amdgpu 0000:01:00.0: Direct firmware load for amdgpu/navi10_mes.bin failed with error -2\n"
               "bluetooth hci0: Direct firmware load for rtl_bt/rtl8761bu_fw.bin failed with error -2\nsomething else\n")
        self.assertEqual(D.firmware_from_log(log), ["firmware-amd-graphics", "firmware-iwlwifi", "firmware-realtek"]); self.assertEqual(D.firmware_from_log("all fine"), [])
    def test_any_device(self):
        self.assertEqual(D.class_packages("056a", "0374", ":030102:"), [])        # a drawing tablet works with the standard drivers
        self.assertEqual(D.class_packages("0b97", "7761", ":0b0000:"), ["pcscd", "libccid"]); self.assertEqual(D.class_packages("1234", "5678", ":030101:"), [])
        a = {"xserver-xorg-input-wacom", "libwacom-common", "pcscd", "firmware-realtek", "extra"}
        p = D.plan_device({"kind": "other", "vendor": "056a", "product": "1", "interfaces": ":030000:", "has_driver": True}, set(), a)
        self.assertEqual(p["action"], "none")                                       # tablet / mouse with a driver: no "needs a driver"
        p = D.plan_device({"kind": "other", "vendor": "0b97", "product": "1", "interfaces": ":0b0000:", "has_driver": False}, set(), a)
        self.assertEqual(p["packages"], ["pcscd"])                                  # a card reader with no driver
        p = D.plan_device({"kind": "wifi", "vendor": "0bda", "product": "8179", "interfaces": ":ff0000:", "has_driver": False}, set(), a, "rtl_nic/rtl8168.fw Direct firmware load for rtl_nic/rtl8168.fw failed", ["extra"])
        self.assertEqual(p["packages"], ["firmware-realtek", "extra"])
        mouse = {"kind": "other", "vendor": "046d", "product": "c077", "interfaces": ":030102:", "has_driver": True, "path": "/sys/bus/usb/devices/1-2"}
        log = "rtw89_8852ae 0000:03:00.0: Direct firmware load for rtw89/x.bin failed\nusb 1-3: Direct firmware load for ath3k-1.fw failed"
        self.assertEqual(D.log_for_device(log, mouse), "")                          # other devices' log lines are not the mouse's
        self.assertEqual(D.plan_device(mouse, set(), a, D.log_for_device(log, mouse), ["extra"])["action"], "none")
        self.assertEqual(D.plan_device({"kind": "other", "vendor": "1234", "product": "1", "interfaces": ":030101:"}, set(), a)["action"], "none")     # a mouse: nothing to do
        self.assertEqual(D.plan_device({"kind": "other", "vendor": "056a", "product": "1", "interfaces": ""}, set(), set())["action"], "none")          # not offered by the sources
    def test_pci(self):
        t = "03:00.0 Network controller [0280]: Realtek RTL8852AE [10ec:8852] (rev 01)\n\tKernel modules: rtw89\n00:02.0 VGA compatible controller [0300]: Intel UHD [8086:9a49]\n\tKernel driver in use: i915\n00:00.0 Host bridge [0600]: Intel [8086:9a14]\n"
        devs = D.pci_devices(t); self.assertEqual(len(devs), 2)                    # the host bridge is skipped
        self.assertEqual(D.plan_pci(devs[0], set(), {"firmware-realtek"}), ["firmware-realtek"]); self.assertEqual(D.plan_pci(devs[1], set(), {"nvidia-driver"}), [])
    def test_usb_devices_from_sysfs(self):
        r = tempfile.mkdtemp(); d = os.path.join(r, "1-2"); os.makedirs(d + "/1-2:1.0")
        for f, v in (("idVendor", "056a"), ("idProduct", "0374"), ("bDeviceClass", "00"), ("product", "Intuos")): open(os.path.join(d, f), "w").write(v + "\n")
        for f, v in (("bInterfaceClass", "03"), ("bInterfaceSubClass", "01"), ("bInterfaceProtocol", "02")): open(os.path.join(d, "1-2:1.0", f), "w").write(v + "\n")
        os.makedirs(os.path.join(r, "usb1")); os.makedirs(os.path.join(r, "2-1")); open(os.path.join(r, "2-1", "idVendor"), "w").write("1d6b\n"); open(os.path.join(r, "2-1", "idProduct"), "w").write("2\n"); open(os.path.join(r, "2-1", "bDeviceClass"), "w").write("09\n")
        devs = D.usb_devices(r); self.assertEqual(len(devs), 1); self.assertEqual((devs[0]["vendor"], devs[0]["interfaces"], devs[0]["has_driver"]), ("056a", ":030102:", False))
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

class IppUsb(unittest.TestCase):
    def test_model_parse(self):
        t = "        printer-make-and-model (textWithoutLanguage) = HP DeskJet 2700 series\n"
        self.assertEqual(D.parse_ipp_model(t), "HP DeskJet 2700 series"); self.assertEqual(D.parse_ipp_model("nothing"), "")
    def test_repoint_usb_queue_to_ipp(self):
        lps = "device for HP_DeskJet_2700: usb://HP/DeskJet%202700?serial=X\ndevice for Other: ipp://x/y\n"
        plan = D.repoint_plan(lps, [("ipp://localhost:60000/ipp/print", "HP DeskJet 2700 series")])
        self.assertEqual(plan, [("HP_DeskJet_2700", "ipp://localhost:60000/ipp/print")])
        self.assertEqual(D.repoint_plan(lps, [("ipp://localhost:60000/ipp/print", "Canon PIXMA")]), [])
    def test_probe_ports(self):
        probe = lambda uri: "Brother HL-L2350DW" if uri.endswith(":60001/ipp/print") else ""
        self.assertEqual(D.ipp_usb_printers(probe), [("ipp://localhost:60001/ipp/print", "Brother HL-L2350DW")])
        self.assertEqual(D.ipp_usb_printers(lambda u: ""), [])
    def test_ipp_binary_roundtrip(self):
        body = D.ipp_request("ipp://localhost:60000/ipp/print"); self.assertTrue(body.startswith(b"\x01\x01\x00\x0b")); self.assertTrue(body.endswith(b"\x03"))
        resp = b"\x01\x01\x00\x00\x00\x00\x00\x01\x04" + b"\x41" + (22).to_bytes(2, "big") + b"printer-make-and-model" + (12).to_bytes(2, "big") + b"HP Ink Tank "
        self.assertEqual(D.parse_ipp_model(resp), "HP Ink Tank")

if __name__ == "__main__": unittest.main()
