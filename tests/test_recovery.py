#!/usr/bin/python3
"""Recovery image, boot menu scripts, backup / restore: on fake directory trees."""
import os, subprocess, sys, tempfile, unittest, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg")
CIA = os.path.join(HERE, "..", "config/includes.chroot_after_packages")
sys.path.insert(0, LIB); os.environ.setdefault("LMG_LOG", tempfile.mkdtemp() + "/log")
import recovery_lib as RC, backup_lib as B


class OlderUpgrade(unittest.TestCase):
    def test_copy_made_while_old_upgrade_runs(self):
        T = tempfile.mkdtemp(); base = T + "/newos"; live = base + "/iso/live"; os.makedirs(live); root = T + "/root"; os.makedirs(root)
        open(live + "/filesystem.squashfs", "wb").write(b"S" * 3000); open(live + "/vmlinuz-6.12", "wb").write(b"K" * 100); open(live + "/initrd.img-6.12", "wb").write(b"I" * 50)
        self.assertTrue(RC.store_from_mounted_upgrade(base, root)); self.assertTrue(RC.status(root)["present"])
        self.assertFalse(RC.store_from_mounted_upgrade(base, root))          # already there: nothing to do
        self.assertFalse(RC.store_from_mounted_upgrade(T + "/none", root))   # no upgrade running
    def test_wrapper_runs_it_once(self):
        s = open(CIA + "/usr/lib/lmg/bin/lmg-update-grub").read()
        self.assertIn("LMG_STORING", s); self.assertLess(s.index("store-mounted-upgrade"), s.index("grub-mkconfig"))


class Firewall(unittest.TestCase):
    def test_connector_rules_live_in_the_image_and_survive_upgrade(self):
        hook = open(CIA + "/../hooks/live/0200-lmg-system.hook.chroot").read()
        for port in ("47111", "47112", "47110"): self.assertIn(port, hook)
        self.assertIn("ufw-before-input", hook)
        import lmgupgrade as G
        self.assertTrue(G.is_kept("etc/ufw/user.rules") if hasattr(G, "is_kept") else any("etc/ufw/user.rules" == p for p in G.KEEP_PREFIX))
        src = open(CIA + "/usr/lib/lmg/lmg_connector.py").read(); self.assertNotIn("connector-fw", src)     # no password prompt, no remembered flag


class Image(unittest.TestCase):
    def setUp(self):
        self.T = tempfile.mkdtemp(); self.live = self.T + "/live"; os.makedirs(self.live)
        open(self.live + "/filesystem.squashfs", "wb").write(b"S" * 3000); open(self.live + "/vmlinuz-6.12", "wb").write(b"K" * 100); open(self.live + "/initrd.img-6.12", "wb").write(b"I" * 50)
        self.root = self.T + "/root"; os.makedirs(self.root)

    def test_files_found(self):
        f = RC.image_files(self.live); self.assertTrue(f[1].endswith("vmlinuz-6.12") and f[2].endswith("initrd.img-6.12"))
        self.assertIsNone(RC.image_files(self.T))

    def test_store_and_replace(self):
        ok, msg = RC.store_image(self.live, self.root, "1.2", margin=0); self.assertTrue(ok, msg)
        st = RC.status(self.root); self.assertTrue(st["present"]); self.assertEqual(st["version"], "1.2"); self.assertEqual(st["size"], 3150)
        self.assertTrue(os.path.exists(self.root + "/lmg-recovery/vmlinuz") and os.path.exists(self.root + "/lmg-recovery/initrd.img"))
        open(self.live + "/filesystem.squashfs", "wb").write(b"N" * 4000)
        ok, msg = RC.store_image(self.live, self.root, "2.0", margin=0); self.assertTrue(ok)
        self.assertEqual(RC.status(self.root)["version"], "2.0"); self.assertEqual(open(self.root + "/lmg-recovery/filesystem.squashfs", "rb").read()[:1], b"N")
        self.assertFalse(os.path.exists(self.root + "/lmg-recovery.new"))

    def test_no_space_keeps_old(self):
        RC.store_image(self.live, self.root, "1.2", margin=0)
        ok, msg = RC.store_image(self.live, self.root, "2.0", margin=10 ** 15); self.assertFalse(ok); self.assertIn("space", msg)
        self.assertTrue(RC.status(self.root)["present"]); self.assertEqual(RC.status(self.root)["version"], "1.2")

    def test_damaged_copy_is_not_present(self):
        RC.store_image(self.live, self.root, "1.2", margin=0)
        open(self.root + "/lmg-recovery/filesystem.squashfs", "wb").write(b"short"); self.assertFalse(RC.status(self.root)["present"])

    def test_progress_reaches_100(self):
        seen = []; RC.store_image(self.live, self.root, "1", progress=lambda p, t: seen.append(p), margin=0); self.assertEqual(int(seen[-1]), 100)


class Grub(unittest.TestCase):
    def test_scripts_are_valid_shell_and_executable(self):
        for n in ("41_lmg_failsafe", "42_lmg_recovery"):
            p = CIA + "/etc/grub.d/" + n; self.assertEqual(subprocess.run(["sh", "-n", p]).returncode, 0, n)
        for n in ("lmg-boot-ok", "lmg-recovery-env", "lmg-shutdown-hold", "lmg-live-setup", "lmg-update-grub"): self.assertEqual(subprocess.run(["sh", "-n", LIB + "/bin/" + n]).returncode, 0, n)

    def test_failsafe_menu_logic(self):
        out = subprocess.run(["sh", CIA + "/etc/grub.d/41_lmg_failsafe"], capture_output=True, text=True).stdout
        for k in ("function lmg_bump", "load_env lmg_try lmg_safe", 'lmg-recovery-menu>lmg-recovery"', "lmg-recovery-safe", "save_env lmg_try", 'set lmg_try=0'): self.assertIn(k, out)
        self.assertEqual(out.count("{"), out.count("}"))
        self.assertNotIn("os-prober", open(CIA + "/etc/grub.d/41_lmg_failsafe").read().replace("# ", "").split("cat <<")[1])

    def test_counter_only_in_lmg_entries(self):
        U = "1111-2222"
        cfg = """set timeout=5
menuentry 'LMG OS' --class gnu-linux --id gnulinux-simple {
\tload_video
\tlinux /boot/vmlinuz-6.12 root=UUID=%s ro quiet splash
\tinitrd /boot/initrd.img-6.12
}
submenu 'Advanced options for LMG OS' --id gnulinux-advanced {
\tmenuentry 'LMG OS, with Linux 6.12' --id adv1 {
\t\tlinux /boot/vmlinuz-6.12 root=UUID=%s ro
\t}
}
menuentry 'Windows Boot Manager (on /dev/sda1)' --class windows --id osprober-efi {
\tchainloader /EFI/Microsoft/Boot/bootmgfw.efi
}
menuentry 'Windows 7 (loader)' --id w7 {
\tntldr /bootmgr
}
menuentry 'Debian (on /dev/sdb2)' --id other {
\tlinux /boot/vmlinuz root=UUID=9999-0000 ro
}
submenu "LMG OS Repair Options" --id lmg-recovery-menu {
\tmenuentry "Repair" --id lmg-recovery {
\t\tlinux /lmg-recovery/vmlinuz boot=live lmg.recovery=1 lmg.root=UUID=%s
\t}
}
""" % (U, U, U)
        new, n = RC.inject_counter(cfg, U)
        self.assertEqual(n, 2); self.assertEqual(new.count("lmg_bump"), 2)
        self.assertEqual(RC.inject_counter(new, U)[1], 0)                       # running it again changes nothing
        for title in ("Windows Boot Manager", "Windows 7", "Debian (on /dev/sdb2)", "LMG OS Repair Options"):
            i = new.index(title); blk = new[i:new.index("\n}", i)]; self.assertNotIn("lmg_bump", blk, title)
        self.assertIn("\tlmg_bump\n\tload_video", new)
        self.assertEqual(new.count("{"), new.count("}"))
        # via the command line tool
        f = tempfile.mkdtemp() + "/grub.cfg"; open(f, "w").write(cfg)
        subprocess.run([sys.executable, LIB + "/recovery_lib.py", "inject", f, U]); self.assertEqual(open(f).read().count("lmg_bump"), 2)

    def test_entry_name_and_iso_menus(self):
        t = open(CIA + "/etc/grub.d/42_lmg_recovery").read(); self.assertIn('submenu "LMG OS Repair Options"', t); self.assertIn("lmg.root=UUID=", t); self.assertIn("live-media-path", t)
        self.assertIn("lmg.repair=1", open(os.path.join(CIA, "..", "includes.binary/boot/grub/grub.cfg")).read())
        self.assertIn("lmg.repair=1", open(os.path.join(CIA, "..", "includes.binary/isolinux/live.cfg")).read())


class Backup(unittest.TestCase):
    def setUp(self):
        self.T = tempfile.mkdtemp(); self.h = self.T + "/home/ali"
        os.makedirs(self.h + "/Docs"); os.makedirs(self.h + "/.cache/x"); os.makedirs(self.h + "/.local/share/Trash/files")
        open(self.h + "/Docs/a.txt", "w").write("hello"); open(self.h + "/.cache/x/c", "w").write("junk"); open(self.h + "/.local/share/Trash/files/t", "w").write("t"); os.symlink("a.txt", self.h + "/Docs/l")

    def test_roundtrip(self):
        seen = []; ok, path = B.create(self.T + "/usb", [self.h], lambda p, t: seen.append(p), name="lmg-backup-test.tar.gz"); self.assertTrue(ok, path)
        self.assertEqual(int(seen[-1]), 100); self.assertFalse(os.path.exists(path + ".part"))
        f = B.find_backups([self.T + "/usb", self.T + "/nothing"]); self.assertEqual(len(f), 1); self.assertEqual(f[0]["homes"], ["ali"])
        r = self.T + "/new"; os.makedirs(r + "/home/ali/Docs"); open(r + "/home/ali/Docs/a.txt", "w").write("OLD"); open(r + "/home/ali/keep.txt", "w").write("keep")
        ok, n = B.restore(path, r); self.assertTrue(ok)
        self.assertEqual(open(r + "/home/ali/Docs/a.txt").read(), "hello"); self.assertEqual(open(r + "/home/ali/keep.txt").read(), "keep")
        self.assertEqual(os.readlink(r + "/home/ali/Docs/l"), "a.txt")
        self.assertFalse(os.path.exists(r + "/home/ali/.cache")); self.assertFalse(os.path.exists(r + "/home/ali/.local/share/Trash"))

    def test_restore_is_confined(self):
        import tarfile, io
        p = self.T + "/lmg-backup-evil.tar.gz"
        with tarfile.open(p, "w:gz") as tar:
            for name in (B.META, "../escape.txt", "etc/passwd", "/abs.txt", "home/ali/ok.txt"):
                data = (json.dumps({"format": 1, "date": 1}) if name == B.META else "x").encode(); ti = tarfile.TarInfo(name); ti.size = len(data); tar.addfile(ti, io.BytesIO(data))
        r = self.T + "/target"; os.makedirs(r); ok, n = B.restore(p, r); self.assertTrue(ok)
        self.assertTrue(os.path.exists(r + "/home/ali/ok.txt")); self.assertFalse(os.path.exists(r + "/etc/passwd")); self.assertFalse(os.path.exists(self.T + "/escape.txt")); self.assertFalse(os.path.exists(r + "/abs.txt"))

    def test_only_chosen_home(self):
        os.makedirs(self.T + "/home/bob"); open(self.T + "/home/bob/f", "w").write("b")
        ok, path = B.create(self.T + "/o", [self.h, self.T + "/home/bob"], name="lmg-backup-two.tar.gz"); r = self.T + "/t2"; os.makedirs(r)
        B.restore(path, r, homes=["bob"]); self.assertTrue(os.path.exists(r + "/home/bob/f")); self.assertFalse(os.path.exists(r + "/home/ali"))


if __name__ == "__main__":
    r = unittest.main(exit=False, verbosity=0)
    print("recovery ok" if r.result.wasSuccessful() else "recovery FAILED")
    sys.exit(0 if r.result.wasSuccessful() else 1)
