#!/usr/bin/env python3
"""Disk operations of the installer on loop devices (run as root in CI): erase, alongside (NTFS and ext4 shrink), free space, manual plan.
Stops after partitioning / file systems / mounting (the copy and chroot steps are tested in the VM end-to-end test)."""
import os, subprocess, sys, tempfile, json
os.environ["LMG_SETUP_TEST"] = "1"; os.environ["LMG_SETUP_LOG"] = "/tmp/lmg-test-setup.log"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import setup_engine as E, setup_disk as D
GiB = 1024 ** 3; MiB = 1024 ** 2
fails = []
def ok(c, m):
    print(("PASS " if c else "FAIL ") + m)
    if not c: fails.append(m)
def sh(*a, **k): return subprocess.run(a, capture_output=True, text=True, **k)
def newdisk(gb, table=None):
    f = tempfile.NamedTemporaryFile(dir="/var/tmp", suffix=".img", delete=False); f.close()
    os.truncate(f.name, gb * GiB)
    dev = sh("losetup", "-Pf", "--show", f.name).stdout.strip()
    if table: sh("parted", "-s", dev, "mklabel", table)
    return dev, f.name
def drop(dev, img):
    for l in reversed(open("/proc/mounts").read().splitlines()):
        if l.startswith(dev): sh("umount", "-l", l.split()[1])
    sh("losetup", "-d", dev); os.unlink(img)
def inst(cfg, uefi):
    cfg = dict(cfg, _skip_disk_check=True, uefi=uefi, hostname="t", username="tester", password="x")
    I = E.Installer(cfg, None)
    return I
def stage(I):
    """prepare + mkfs + mount, then report"""
    I.prepare(); I.make_fs(); I.mount_all()
    return I

# 1. erase, UEFI, encrypted
dev, img = newdisk(20)
try:
    I = inst({"mode": "erase", "disk": dev, "encrypt": True, "luks_pass": "pw"}, True)
    stage(I)
    L = D.layout(dev, deep=False)
    ok(len([p for p in L["parts"] if p["kind"] == "part"]) == 3, "erase+encrypt: ESP, /boot and LUKS root exist")
    ok(os.path.ismount(E.TARGET + "/boot/efi") and os.path.ismount(E.TARGET + "/boot"), "erase+encrypt: boot partitions mounted")
    I.fstab() if os.path.isdir(E.TARGET + "/etc") or os.makedirs(E.TARGET + "/etc", exist_ok=True) is None else None
    ft = open(E.TARGET + "/etc/fstab").read(); ok("/boot/efi" in ft and "/boot ext4" in ft, "fstab has boot and efi")
    I.cleanup()
finally: drop(dev, img)

# 2. alongside an NTFS partition (data must survive the shrink)
dev, img = newdisk(30, "gpt")
try:
    sh("parted", "-s", dev, "mkpart", "EFI", "fat32", "1MiB", "301MiB", "set", "1", "esp", "on")
    sh("parted", "-s", dev, "mkpart", "Windows", "ntfs", "301MiB", "100%")
    sh("udevadm", "settle"); sh("partprobe", dev)
    sh("mkfs.vfat", "-F", "32", dev + "p1"); r = sh("mkfs.ntfs", "-F", "-Q", "-L", "Windows", dev + "p2"); ok(r.returncode == 0, "mkfs.ntfs: " + r.stderr[-80:])
    os.makedirs("/mnt/lmgt", exist_ok=True)
    sh("mount", "-t", "ntfs-3g", dev + "p2", "/mnt/lmgt"); os.makedirs("/mnt/lmgt/Windows/System32"); open("/mnt/lmgt/Windows/System32/x.dll", "w").write("DATA" * 1000); sh("umount", "/mnt/lmgt")
    L = D.layout(dev); w = [p for p in L["parts"] if p.get("os") == "Windows"]
    ok(len(w) == 1 and w[0]["can_shrink"], "NTFS: Windows found and shrinkable (%s)" % (w and w[0].get("why")))
    cfg = {"mode": "alongside", "disk": dev, "shrink_dev": dev + "p2", "lmg_size": 12 * GiB}
    I = inst(cfg, True); stage(I)
    L = D.layout(dev, deep=False); ps = [p for p in L["parts"] if p["kind"] == "part"]
    ok(len(ps) == 3 and ps[2]["size"] >= 11.5 * GiB, "alongside NTFS: new root partition of about 12 GB")
    ok(ps[1]["size"] < 18.5 * GiB and I.root_item["dev"] == ps[2]["dev"], "Windows partition was made smaller")
    ok(not any(i["format"] for i in I.items if i["mount"] == "/boot/efi"), "existing ESP is kept (not formatted)")
    I.cleanup()
    sh("mount", "-t", "ntfs-3g", dev + "p2", "/mnt/lmgt"); ok(os.path.exists("/mnt/lmgt/Windows/System32/x.dll") and open("/mnt/lmgt/Windows/System32/x.dll").read() == "DATA" * 1000, "NTFS: Windows data survived"); sh("umount", "/mnt/lmgt")
finally: drop(dev, img)

# 3. alongside ext4 (BIOS, msdos table)
dev, img = newdisk(20, "msdos")
try:
    sh("parted", "-s", dev, "mkpart", "primary", "ext4", "1MiB", "100%"); sh("udevadm", "settle")
    sh("mkfs.ext4", "-F", "-q", dev + "p1"); sh("mount", dev + "p1", "/mnt/lmgt"); open("/mnt/lmgt/keep.txt", "w").write("hello"); sh("umount", "/mnt/lmgt")
    I = inst({"mode": "alongside", "disk": dev, "shrink_dev": dev + "p1", "lmg_size": 12 * GiB}, False); stage(I)
    ps = [p for p in D.layout(dev, deep=False)["parts"] if p["kind"] == "part"]
    ok(len(ps) == 2 and ps[1]["size"] >= 11.5 * GiB, "alongside ext4 on an msdos disk")
    I.cleanup(); sh("mount", dev + "p1", "/mnt/lmgt"); ok(open("/mnt/lmgt/keep.txt").read() == "hello", "ext4 data survived"); sh("umount", "/mnt/lmgt")
finally: drop(dev, img)

# 4. free space + BIOS on GPT (bios_grub is created)
dev, img = newdisk(20, "gpt")
try:
    sh("parted", "-s", dev, "mkpart", "other", "ext4", "1MiB", "4GiB"); sh("udevadm", "settle")
    L = D.layout(dev, deep=False); fr = [p for p in L["parts"] if p["kind"] == "free"][0]
    I = inst({"mode": "free", "disk": dev, "free_start": fr["start"], "free_end": fr["end"]}, False); stage(I)
    L = D.layout(dev, deep=False); ps = [p for p in L["parts"] if p["kind"] == "part"]
    ok(len(ps) == 3 and any(p["bios_grub"] for p in ps), "free space on GPT/BIOS: bios_grub + root")
    I.cleanup()
finally: drop(dev, img)

# 5. manual: delete one partition, create ESP + root + swap, keep and use another as /home without formatting
dev, img = newdisk(30, "gpt")
try:
    sh("parted", "-s", dev, "mkpart", "a", "ext4", "1MiB", "5GiB", "mkpart", "b", "ext4", "5GiB", "10GiB"); sh("udevadm", "settle")
    sh("mkfs.ext4", "-F", "-q", dev + "p2"); sh("mount", dev + "p2", "/mnt/lmgt"); open("/mnt/lmgt/keep.txt", "w").write("home"); sh("umount", "/mnt/lmgt")
    plan = {"delete": [dev + "p1"], "use": [{"dev": dev + "p2", "mount": "/home", "format": False, "fs": "ext4"}],
            "create": [{"start": 1 * MiB, "end": 513 * MiB - 1, "fs": "fat32", "mount": "/boot/efi", "flag": "esp", "label": "EFI"},
                       {"start": 513 * MiB, "end": 4 * GiB - 1, "fs": "swap", "mount": "swap", "flag": "", "label": "swap"},
                       {"start": 10 * GiB, "end": 30 * GiB - 2 * MiB, "fs": "ext4", "mount": "/", "flag": "", "label": "lmg-root"}]}
    cfg = {"mode": "manual", "disk": dev, "plan": plan}
    I = inst(cfg, True)
    probs = E._validate_manual(dict(cfg, uefi=True), D.layout(dev, deep=False), True); ok(probs == [], "manual plan validates: %s" % probs)
    stage(I)
    ok(os.path.ismount(E.TARGET + "/home") and open(E.TARGET + "/home/keep.txt").read() == "home", "manual: /home kept with its data (not formatted)")
    I.fstab(); ft = open(E.TARGET + "/etc/fstab").read() if os.path.exists(E.TARGET + "/etc/fstab") else ""
    I.cleanup()
    bad = E._validate_manual(dict(cfg, plan={"delete": [], "use": [], "create": []}), D.layout(dev, deep=False), True)
    ok(bool(bad), "manual: an empty plan is refused")
finally: drop(dev, img)
print("FAILED: %d" % len(fails) if fails else "ALL OK")
sys.exit(1 if fails else 0)
