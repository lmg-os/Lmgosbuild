#!/usr/bin/python3
"""Tests of usbguard.py with a fake sysfs and fake drive contents (no hardware, no root)."""
import os, sys, tempfile, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
T = tempfile.mkdtemp(prefix="lmgusb")
os.environ.update(LMG_SYS_USB=T + "/sys", LMG_USB_EVENTS=T + "/ev", LMG_USB_TRUST=T + "/trust", LMG_USB_CONF=T + "/conf")
import usbguard as G
bad = []
def check(n, c, i=""):
    print(("PASS " if c else "FAIL ") + n + ("" if c else "  " + str(i)))
    if not c: bad.append(n)

def dev(busid, classes, vid="0951", pid="1666", prod="DataTraveler"):
    d = f"{T}/sys/{busid}"; os.makedirs(d)
    for n, v in (("idVendor", vid), ("idProduct", pid), ("product", prod), ("manufacturer", "Kingston")):
        open(f"{d}/{n}", "w").write(v + "\n")
    for i, c in enumerate(classes):
        os.makedirs(f"{d}/{busid}:1.{i}"); open(f"{d}/{busid}:1.{i}/bInterfaceClass", "w").write("%02x\n" % c)
    return d

# ---- the device
r = G.classify_device(dev("1-1", [8])); check("plain flash drive is ok", r["level"] == "ok", r)
r = G.classify_device(dev("1-2", [8, 3])); check("drive + keyboard = danger", r["level"] == "danger" and "usb_composite_hid" in r["reasons"], r)
r = G.classify_device(dev("1-3", [8, 2, 10])); check("drive + network/serial = danger", r["level"] == "danger", r)
r = G.classify_device(dev("1-4", [8, 255])); check("drive + vendor interface = warn", r["level"] == "warn", r)
r = G.classify_device(dev("1-5", [3])); check("plain keyboard is ok", r["level"] == "ok", r)
r = G.classify_device(dev("1-6", [3], vid="16c0", pid="0486", prod="Teensyduino")); check("Teensy is flagged", r["level"] == "warn", r)
r = G.classify_device(dev("1-7", [3], prod="USB Rubber Ducky")); check("Rubber Ducky is flagged", r["level"] == "danger", r)
check("authorize rejects bad ids", not G.set_authorized("../../etc", False) and not G.set_authorized("x", True))
open(f"{T}/sys/1-1/authorized", "w").write("1")
check("authorize writes 0", G.set_authorized("1-1", False) and open(f"{T}/sys/1-1/authorized").read() == "0")

# ---- the files
def tree(files):
    d = tempfile.mkdtemp(dir=T)
    for rel, data in files.items():
        p = os.path.join(d, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(data)
    return d
r = G.scan_tree(tree({"photo.jpg": b"\xff\xd8\xff", "doc/readme.txt": b"hi", "movie.mp4": b"\x00\x00\x00\x18ftyp"})); check("clean drive is ok", r["level"] == "ok" and r["files"] == 3, r)
r = G.scan_tree(tree({"autorun.inf": b"[autorun]\nopen=virus.exe\n", "virus.exe": b"MZ"})); check("autorun with open= is danger", r["level"] == "danger", r)
r = G.scan_tree(tree({"autorun.inf": b"[autorun]\nlabel=My stick\n"})); check("autorun without action is warn", r["level"] == "warn", r)
r = G.scan_tree(tree({"holiday.jpg.exe": b"MZ"})); check("double extension is danger", r["level"] == "danger", r)
r = G.scan_tree(tree({"pics/cat.jpg": b"MZ\x90\x00"})); check("program disguised as a picture is danger", r["level"] == "danger", r)
r = G.scan_tree(tree({"Photos.lnk": b"L", "Photos/a.jpg": b"x", "run.vbs": b"x"})); check("shortcut virus (folder-named shortcut + program) is danger", r["level"] == "danger", r)
r = G.scan_tree(tree({"Portable.lnk": b"L", "app.exe": b"MZ"})); check("portable app with a shortcut is NOT flagged", r["level"] == "ok", r)
r = G.scan_tree(tree({"site/app.js": b"x", "tool.jar": b"x", "a.desktop": b"x", "run.sh": b"x", "readme.cmd": b"x"})); check("ordinary files (.js .jar .desktop .sh) are NOT flagged", r["level"] == "ok", r)
r = G.scan_tree(tree({"a.bat": b"x", "b.ps1": b"x", "c.vbs": b"x"})); check("many launcher scripts is only a note (warn)", r["level"] == "warn", r)
r = G.scan_tree(tree({"one.bat": b"x"})); check("one script is not flagged", r["level"] == "ok", r)
d = tree({"x.txt": b"x"}); os.symlink("/etc", d + "/link")
r = G.scan_tree(d); check("symlink is ignored, not followed", r["level"] == "ok" and r["files"] == 1, r)
d = tree({f"f{i}.txt": b"x" for i in range(50)}); r = G.scan_tree(d, max_files=10); check("scan limit works", r["truncated"] is True, r)
r = G.scan_tree(T + "/does-not-exist"); check("unreadable drive handled", r["level"] == "warn", r)

# ---- exit codes: only real errors are errors
check("fsck.vfat 0 = ok", G.fs_state("vfat", 0) == "ok")
check("fsck.vfat 1 = errors", G.fs_state("vfat", 1) == "errors")
check("fsck.vfat 2 (usage) is NOT an error", G.fs_state("vfat", 2) == "unchecked")
check("missing tool / timeout are NOT errors", G.fs_state("exfat", 127) == "unchecked" and G.fs_state("ext4", 124) == "unchecked")
check("e2fsck 4 = errors left, 8 = operational", G.fs_state("ext4", 4) == "errors" and G.fs_state("ext4", 8) == "unchecked")
check("ntfs dirty = errors", G.fs_state("ntfs", 1, "Volume is dirty") == "errors" and G.fs_state("ntfs", 1, "something odd") == "unchecked")
check("repair has a gentle and a strong pass", [c[1] for c in G.repair_commands("vfat", "/dev/sdb1")] == ["-a", "-y"] and len(G.repair_commands("ntfs", "/dev/sdb1")) == 2)
check("no repair for unknown fs", G.repair_fs("/dev/sdb1", "zfs")[0] is False)
# ---- check_partition never bothers the user with things it cannot check
G.props = lambda dev: {"ID_FS_TYPE": "crypto_LUKS", "ID_VENDOR": "A", "ID_MODEL": "B"}
ev = G.check_partition("/dev/sdb1"); check("encrypted/unknown fs: no warning", ev["level"] == "ok" and ev["fs_ok"] and not ev["findings"], ev)
check("after_repair flag", G.check_partition("/dev/sdb1", after_repair=True)["after_repair"] is True)
# ---- judged drives are not asked about again (also after the guard restarted)
os.environ["LMG_USB_JUDGED"] = T + "/judged"; G.JUDGED = T + "/judged"
check("not judged yet", not G.judged("blk:/dev/sdb1", "U1"))
G.judge_add("blk:/dev/sdb1", "U1"); check("judged is remembered", G.judged("blk:/dev/sdb1", "U1") and not G.judged("blk:/dev/sdb1", "U2"))
G.judge_forget("blk:/dev/sdb1"); check("forgotten when unplugged", not G.judged("blk:/dev/sdb1", "U1"))
open(T + "/mounts", "w").write("/dev/sdb1 /media/x vfat rw 0 0\n"); G.PROC_MOUNTS = T + "/mounts"
check("mounted drive is detected", G.is_mounted("/dev/sdb1") and not G.is_mounted("/dev/sdc1"))
# ---- file system tools / device names
check("vfat check cmd", G.fs_commands("vfat", "/dev/sdb1") == ["fsck.vfat", "-n", "/dev/sdb1"])
check("vfat repair cmd", G.fs_commands("vfat", "/dev/sdb1", True) == ["fsck.vfat", "-a", "/dev/sdb1"])
check("ntfs check is read-only", G.fs_commands("ntfs", "/dev/sdb1")[:2] == ["ntfsfix", "-n"])
check("unknown fs has no tool", G.fs_commands("zfs", "/dev/sdb1") is None)
check("device name validation", not G.VALID_DEV.match("/dev/sda; rm -rf /") and not G.VALID_DEV.match("/dev/nvme0n1") and G.VALID_DEV.match("/dev/sdb1"))
# ---- events, trust, config
G.emit({"type": "x"}); check("event written", json.loads(open(T + "/ev").read().splitlines()[-1])["type"] == "x")
check("config defaults", G.config() == {"guard": False, "panic_reboot": True})
G.trust_add("1-9"); check("trust remembered", "1-9" in G.trusted_recent() and "1-8" not in G.trusted_recent())
# ---- on demand: the guard only runs while needed
check("usb devices listed (no interfaces)", G.list_usb_busids() == ["1-1", "1-2", "1-3", "1-4", "1-5", "1-6", "1-7"], G.list_usb_busids())
import time as _t
now = _t.time()
os.remove(T + "/trust")
check("stays while recently active", G.should_exit(now, now - 30) is False)
check("quits when quiet", G.should_exit(now, now - 500) is True)
check("never quits during a check", G.should_exit(now, now - 500, busy_checks=1) is False)
G.trust_add("1-2")
check("never quits while a trusted device is watched", G.should_exit(now, now - 500) is False)
print("\n%d failed" % len(bad)); sys.exit(1 if bad else 0)
