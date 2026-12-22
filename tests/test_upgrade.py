#!/usr/bin/python3
"""lmgupgrade: version logic, release picking and the data-preserving sync on fake directory trees."""
import os, sys, tempfile, shutil, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
os.environ.setdefault("LMG_LOG", tempfile.mkdtemp() + "/log")
import lmgupgrade as G


def put(root, rel, text="x", mtime=None):
    p = os.path.join(root, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(text)
    if mtime: os.utime(p, (mtime, mtime))
    return p


def stanza(name, ver="1", status="install ok installed"):
    return f"Package: {name}\nStatus: {status}\nVersion: {ver}\nArchitecture: amd64\nDescription: {name}"


def mkpkg(root, name, files):
    os.makedirs(root + "/var/lib/dpkg/info", exist_ok=True)
    open(f"{root}/var/lib/dpkg/info/{name}.list", "w").write("/.\n" + "\n".join("/" + f for f in files) + "\n")


class Versions(unittest.TestCase):
    def test_compare(self):
        self.assertTrue(G.is_newer("v1.1", "1.0")); self.assertTrue(G.is_newer("1.10", "1.9"))
        self.assertFalse(G.is_newer("1.0", "1.0")); self.assertFalse(G.is_newer("v1.0.0", "1.0")); self.assertFalse(G.is_newer("", "1.0"))

    def test_pick(self):
        rel = [{"tag_name": "v1.0", "assets": [{"name": "a.iso", "browser_download_url": "u", "size": 1}]},
               {"tag_name": "v1.1", "draft": True, "assets": [{"name": "a.iso", "browser_download_url": "u", "size": 1}]},
               {"tag_name": "v1.2", "assets": [{"name": "LMG.iso.part01", "browser_download_url": "p1", "size": 5}, {"name": "LMG.iso.part00", "browser_download_url": "p0", "size": 5},
                                              {"name": "LMG.iso.sha256", "browser_download_url": "s", "size": 1}]},
               {"tag_name": "v1.3", "assets": []}]
        b = G.pick_release(rel, "1.0")
        self.assertEqual(b["version"], "1.2"); self.assertEqual([f["name"] for f in b["files"]], ["LMG.iso.part00", "LMG.iso.part01"])
        self.assertEqual(b["sha_url"], "s"); self.assertEqual(b["size"], 10)
        self.assertIsNone(G.pick_release(rel, "1.2"))

    def test_check_offline(self):
        T = tempfile.mkdtemp(); G.INFO = T + "/i.json"
        r = G.check("1.0", fetch=lambda: (_ for _ in ()).throw(OSError("no net")))
        self.assertFalse(r["available"]); self.assertIn("no net", r["error"])


class SysRepair(unittest.TestCase):
    def test_setuid_survives_sync(self):
        T = tempfile.mkdtemp(); new, old = T + "/new", T + "/old"
        os.chmod(put(new, "usr/bin/sudo", "NEW"), 0o4755); put(old, "usr/bin/sudo", "OLD")
        G.sync_tree(new, old)
        self.assertEqual(os.stat(old + "/usr/bin/sudo").st_mode & 0o7777, 0o4755)

    def test_accounts_and_modes(self):
        import sysrepair as R, pwd, grp
        T = tempfile.mkdtemp(); me, mg = pwd.getpwuid(os.getuid()).pw_name, grp.getgrgid(os.getgid()).gr_name
        p = put(T, "usr/bin/tool"); os.chmod(p, 0o755)
        put(T, R.MANIFEST, __import__("json").dumps({"groups": [{"name": "lmg-none-grp", "members": []}],
            "users": [], "files": [["/usr/bin/tool", 0o4755, me, mg]]}))
        cmds = []
        r = R.repair(T, run=lambda c: cmds.append(c) or 0)
        self.assertIn(["groupadd", "--system", "lmg-none-grp"], cmds)
        self.assertEqual(r["fixed"], 1); self.assertEqual(os.stat(p).st_mode & 0o7777, 0o4755)
        self.assertIsNone(R.repair(T, run=lambda c: 0))     # once per image


class Sync(unittest.TestCase):
    def setUp(self):
        self.T = tempfile.mkdtemp(); self.old, self.new = self.T + "/old", self.T + "/new"
        os.makedirs(self.old); os.makedirs(self.new)
        # --- old installed system (v1.0): system pkgs, user data, user-installed package
        put(self.old, "usr/bin/tool", "OLD", 1000); put(self.old, "usr/bin/gone", "GONE"); put(self.old, "usr/share/lmg/app.txt", "OLD", 1000)
        mkpkg(self.old, "lmgcore", ["usr/bin/tool", "usr/bin/gone", "usr/share/lmg/app.txt"])
        put(self.old, "usr/bin/htop2", "USERPKG"); mkpkg(self.old, "htop2", ["usr/bin/htop2"])
        put(self.old, "var/lib/dpkg/status", "\n\n".join([stanza("lmgcore", "1"), stanza("htop2", "3")]) + "\n")
        put(self.old, "home/ali/doc.txt", "MY DATA"); put(self.old, "home/ali/.config/x", "cfg"); put(self.old, "root/.bash_history", "h")
        put(self.old, "etc/passwd", "ali:x:1000\n"); put(self.old, "etc/shadow", "ali:HASH\n"); put(self.old, "etc/fstab", "UUID=1 / ext4\n")
        put(self.old, "etc/hostname", "alis-pc\n"); put(self.old, "etc/NetworkManager/system-connections/wifi.nmconnection", "psk=secret")
        put(self.old, "etc/default/locale", "LANG=fa_IR.UTF-8\n"); put(self.old, "etc/lmg-release", "LMG OS 1.0\n")
        put(self.old, "etc/lightdm/lightdm.conf.d/60-lmg-autologin.conf", "autologin-user=ali\n"); put(self.old, "boot/grub/grub.cfg", "OLDGRUB")
        put(self.old, "var/lib/lmg/state.json", "{}")
        # --- new image (v1.1)
        put(self.new, "usr/bin/tool", "NEW", 2000); put(self.new, "usr/bin/added", "ADDED"); put(self.new, "usr/share/lmg/app.txt", "NEW", 2000)
        mkpkg(self.new, "lmgcore", ["usr/bin/tool", "usr/bin/added", "usr/share/lmg/app.txt"])
        put(self.new, "usr/lib/live/boot", "LIVE"); mkpkg(self.new, "live-boot", ["usr/lib/live/boot"])
        put(self.new, "usr/bin/calamares", "CAL"); mkpkg(self.new, "calamares", ["usr/bin/calamares"])
        put(self.new, "var/lib/dpkg/status", "\n\n".join([stanza("lmgcore", "2"), stanza("live-boot", "1"), stanza("calamares", "1")]) + "\n")
        put(self.new, "etc/passwd", "user:x:1000\n"); put(self.new, "etc/shadow", "user:LIVEHASH\n"); put(self.new, "etc/fstab", "live\n")
        put(self.new, "etc/hostname", "lmgos\n"); put(self.new, "etc/default/locale", "LANG=en_US.UTF-8\n"); put(self.new, "etc/lmg-release", "LMG OS 1.1\n")
        put(self.new, "home/user/.bashrc", "live user"); put(self.new, "boot/grub/grub.cfg", "NEWGRUB"); put(self.new, "boot/initrd.img-6.1", "LIVE INITRD")
        put(self.new, "etc/lightdm/lightdm.conf.d/50-lmg.conf", "new greeter\n")
        os.symlink("usr/bin/tool", self.new + "/usr/bin/toollink")

    def tearDown(self): shutil.rmtree(self.T, ignore_errors=True)

    def rd(self, rel):
        with open(os.path.join(self.old, rel)) as f: return f.read()

    def test_upgrade(self):
        res = G.upgrade_tree(self.new, self.old, backup_dir=self.T + "/bk")
        # system updated
        self.assertEqual(self.rd("usr/bin/tool"), "NEW"); self.assertEqual(self.rd("usr/bin/added"), "ADDED")
        self.assertEqual(self.rd("etc/lmg-release"), "LMG OS 1.1\n"); self.assertEqual(os.readlink(self.old + "/usr/bin/toollink"), "usr/bin/tool")
        self.assertEqual(self.rd("etc/lightdm/lightdm.conf.d/50-lmg.conf"), "new greeter\n")
        # a file the new version dropped is removed, user package kept
        self.assertFalse(os.path.exists(self.old + "/usr/bin/gone")); self.assertEqual(self.rd("usr/bin/htop2"), "USERPKG")
        # user data and identity untouched
        self.assertEqual(self.rd("home/ali/doc.txt"), "MY DATA"); self.assertEqual(self.rd("home/ali/.config/x"), "cfg"); self.assertEqual(self.rd("root/.bash_history"), "h")
        self.assertEqual(self.rd("etc/passwd"), "ali:x:1000\n"); self.assertEqual(self.rd("etc/shadow"), "ali:HASH\n"); self.assertEqual(self.rd("etc/fstab"), "UUID=1 / ext4\n")
        self.assertEqual(self.rd("etc/hostname"), "alis-pc\n"); self.assertEqual(self.rd("etc/default/locale"), "LANG=fa_IR.UTF-8\n")
        self.assertEqual(self.rd("etc/NetworkManager/system-connections/wifi.nmconnection"), "psk=secret")
        self.assertEqual(self.rd("etc/lightdm/lightdm.conf.d/60-lmg-autologin.conf"), "autologin-user=ali\n")
        self.assertEqual(self.rd("var/lib/lmg/state.json"), "{}"); self.assertEqual(self.rd("boot/grub/grub.cfg"), "OLDGRUB")
        # live-only parts never arrive
        self.assertFalse(os.path.exists(self.old + "/home/user")); self.assertFalse(os.path.exists(self.old + "/usr/lib/live/boot"))
        self.assertFalse(os.path.exists(self.old + "/usr/bin/calamares")); self.assertFalse(os.path.exists(self.old + "/boot/initrd.img-6.1"))
        st = self.rd("var/lib/dpkg/status")
        self.assertIn("Package: lmgcore", st); self.assertIn("Version: 2", st); self.assertIn("Package: htop2", st)
        self.assertNotIn("live-boot", st); self.assertNotIn("calamares", st)
        self.assertEqual(res["kept_user"], ["htop2"]); self.assertTrue(os.path.exists(self.T + "/bk/dpkg-status.old"))

    def test_repair_finds_damaged_file_with_right_size_and_time(self):
        import repair_lib as R
        big = 5 * 2**20
        put(self.new, "usr/lib/big.bin", "A" * big, mtime=1_700_000_000); put(self.old, "usr/lib/big.bin", "B" * big, mtime=1_700_000_000)
        G.upgrade_tree(self.new, self.old)
        self.assertEqual(self.rd("usr/lib/big.bin")[:3], "BBB")          # an upgrade trusts size + time (fast)
        R.repair_files(self.new, self.old, verify=True)
        self.assertEqual(self.rd("usr/lib/big.bin")[:3], "AAA")          # a repair compares the contents
        self.assertFalse(G.VERIFY); self.assertEqual(self.rd("home/ali/doc.txt"), "MY DATA"); self.assertEqual(self.rd("etc/passwd"), "ali:x:1000\n")

    def test_rerun_is_safe(self):
        G.upgrade_tree(self.new, self.old); a = self.rd("var/lib/dpkg/status")
        G.upgrade_tree(self.new, self.old)
        self.assertEqual(self.rd("var/lib/dpkg/status"), a); self.assertEqual(self.rd("home/ali/doc.txt"), "MY DATA"); self.assertEqual(self.rd("usr/bin/htop2"), "USERPKG")
        left = [f for _, _, fs in os.walk(self.old) for f in fs if f.endswith(".lmgnew")]
        self.assertEqual(left, [])

    def test_base_list_protects_dropped_package_only_when_known(self):
        # with a base list (v1.1+ system) a package that was system and is gone from the new image loses its files; user ones stay
        put(self.old, "usr/share/lmg/base-packages.txt", "lmgcore\noldpkg\n"); put(self.old, "usr/bin/oldpkgbin", "OLD")
        mkpkg(self.old, "oldpkg", ["usr/bin/oldpkgbin"])
        s = self.rd("var/lib/dpkg/status"); put(self.old, "var/lib/dpkg/status", s + "\n" + stanza("oldpkg") + "\n")
        G.upgrade_tree(self.new, self.old)
        self.assertFalse(os.path.exists(self.old + "/usr/bin/oldpkgbin")); self.assertTrue(os.path.exists(self.old + "/usr/bin/htop2"))
        self.assertNotIn("Package: oldpkg", self.rd("var/lib/dpkg/status"))

    def test_user_package_file_is_not_deleted_if_shared(self):
        put(self.old, "usr/share/lmg/base-packages.txt", "lmgcore\n")
        G.upgrade_tree(self.new, self.old); self.assertEqual(self.rd("usr/bin/htop2"), "USERPKG")


class Excl(unittest.TestCase):
    def test_paths(self):
        for p in ("home/a/b", "root", "etc/shadow", "etc/ssh/ssh_host_rsa_key", "boot/efi/EFI", "boot/initrd.img-6.1", "var/lib/lmg/x", "etc/fstab"):
            self.assertTrue(G.excluded(p), p)
        for p in ("usr/bin/ls", "etc/lmg-release", "boot/vmlinuz-6.1", "usr/lib/lmg/x.py", "etc/lightdm/lightdm.conf.d/50-lmg.conf"):
            self.assertFalse(G.excluded(p), p)


if __name__ == "__main__":
    unittest.main(verbosity=1)
