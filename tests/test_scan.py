import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import repair_lib as R, backup_lib as B

with tempfile.TemporaryDirectory() as d:
    home = d + "/h/me"; os.makedirs(home); open(home + "/a.txt", "w").write("x")
    for sub in ("USB", "USB/Backups", "Users/me/Desktop", "Windows/System32", "a/b/c/d/e"):
        os.makedirs(d + "/drive/" + sub)
    assert B.create(d + "/drive/USB", [home], name="lmg-backup-x-20250101-0101.tar.gz")[0]
    assert B.create(d + "/drive/Users/me/Desktop", [home], name="lmg-backup-y-20250202-0202.tar.gz")[0]
    assert B.create(d + "/drive/a/b/c/d/e", [home], name="lmg-backup-z-20250303-0303.tar.gz")[0]      # too deep: not looked for
    dirs = R._dirs_below(d + "/drive")
    assert d + "/drive" in dirs and d + "/drive/USB" in dirs and d + "/drive/Users/me/Desktop" in dirs
    assert not any("Windows" in x for x in dirs), "big system folders must be skipped"
    assert not any(x.endswith("/d/e") or x.endswith("/c/d") for x in dirs), "depth is limited to 3"
    found = [b for x in dirs for b in B.find_backups([x])]
    names = sorted(os.path.basename(b["path"]) for b in found)
    assert names == ["lmg-backup-x-20250101-0101.tar.gz", "lmg-backup-y-20250202-0202.tar.gz"], names
    # a drive with 100000 folders must not be walked completely
    big = d + "/big"; os.makedirs(big)
    for i in range(300): os.makedirs("%s/f%d" % (big, i))
    assert len(R._dirs_below(big, limit=50)) <= 51
print("scan ok")
