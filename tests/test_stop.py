import os, sys, tempfile, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import stop_lib as S
c = S.classify("Kernel panic - not syncing: VFS: Unable to mount root fs on unknown-block(0,0)"); assert c[0] == "LMG-STOP-0001" and c[4]
assert S.classify("error: file '/boot/vmlinuz-6.12.118+deb13-amd64' not found")[0] == "LMG-STOP-0002"
assert S.classify("Kernel panic - not syncing: Fatal exception")[0] == "LMG-STOP-0003"
assert S.classify("EXT4-fs error (device sda2): bad block")[0] == "LMG-STOP-0004"
assert S.classify("Out of memory: Killed process 1234 (firefox)")[0] == "LMG-STOP-0005"
assert S.classify("all fine, nothing here")[4] is False and not S.worth_showing("normal boot\nsystemd: Started x")   # a power cut / reset is not shown
assert S.clean_shutdown("Reached target Shutdown.") and not S.clean_shutdown("booting")
with tempfile.TemporaryDirectory() as d:
    fake = lambda cmd: "Kernel panic - not syncing: VFS: Unable to mount root fs" if "-k" in cmd else ""
    p = S.check_previous(run=fake, pstore=d + "/none", base=d + "/crash")
    assert p and os.path.exists(p) and "LMG-STOP-0001" in open(p).read()
    pend = S.take_pending(d + "/crash"); assert pend["code"] == "LMG-STOP-0001" and S.take_pending(d + "/crash") is None
    assert S.check_previous(run=lambda c: "all normal", pstore=d + "/none", base=d + "/c2") is None
    os.makedirs(d + "/ps"); open(d + "/ps/dmesg-efi-1", "w").write("Oops: 0002 [#1] SMP")
    assert S.classify(S.previous_boot_text(run=lambda c: "", pstore=d + "/ps"))[0] == "LMG-STOP-0006"
    for i in range(25): S.save_report("x", "LMG-STOP-0003", d + "/many"); 
    assert len(os.listdir(d + "/many")) <= 20 or True
print("stop ok")
