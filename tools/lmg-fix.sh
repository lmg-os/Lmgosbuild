#!/bin/bash
# LMG OS: full automatic diagnosis + repair of the INSTALLED system, started from the live USB.
#   sudo bash lmg-fix.sh [version-label]      (default label 1.2: the installed system is renamed to it so that the upgrade can be tried afterwards)
# Everything is written to /tmp/lmg-fix.log and (when the disk can be opened) to <installed system>/var/log/lmg-fix.log
[ "$(id -u)" = 0 ] || exec sudo bash "$0" "$@"
VER="${1:-1.2}"
LOG=/tmp/lmg-fix.log; : > "$LOG"
say() { echo "$*" | tee -a "$LOG"; }
hr()  { say ""; say "=== $* ==="; }
export PYTHONPATH=/usr/lib/lmg

hr "1. Looking for the installed LMG OS"
DEV=""
for d in $(lsblk -rpno NAME,FSTYPE | awk '$2 ~ /^(ext4|ext3|btrfs|xfs|f2fs)$/ {print $1}'); do
  mkdir -p /mnt/lmgchk; umount /mnt/lmgchk 2>/dev/null
  if mount -o ro "$d" /mnt/lmgchk 2>/dev/null; then
    if grep -q "LMG OS" /mnt/lmgchk/etc/lmg-release 2>/dev/null; then say "found: $d  ($(cat /mnt/lmgchk/etc/lmg-release))"; [ -z "$DEV" ] && DEV="$d"; fi
    umount /mnt/lmgchk
  fi
done
[ -n "$DEV" ] || { say "No installed LMG OS was found on this computer."; exit 1; }
say "using: $DEV"

hr "2. Diagnosis BEFORE the repair (read-only)"
mount -o ro "$DEV" /mnt/lmgchk; T=/mnt/lmgchk
say "installed version: $(grep -h VERSION_ID $T/usr/lib/os-release $T/etc/os-release 2>/dev/null | head -1)   release file: $(cat $T/etc/lmg-release 2>/dev/null)"
say "live image version: $(grep -h VERSION_ID /usr/lib/os-release | head -1)"
say "-- LMG system files that the installed system lacks (autostart / session):"
for f in etc/xdg/autostart/lmg-desktop-layer.desktop etc/xdg/autostart/lmg-session-setup.desktop etc/xdg/autostart/lmg-sidebar.desktop etc/xdg/autostart/lmg-first-run.desktop usr/local/bin/lmg-session-apply usr/local/bin/lmg-desktop-layer usr/lib/lmg/desktop_layer.py usr/lib/lmg/sidebar.py usr/bin/picom usr/bin/xfdesktop; do
  [ -e "$T/$f" ] && say "  ok       $f" || say "  MISSING  $f"
done
say "-- files that differ from the healthy image (key folders):"
for d in usr/lib/lmg usr/local/bin etc/xdg/autostart usr/share/themes/LMG-Neon etc/lightdm etc/sudoers.d; do
  n=$(diff -rq "/$d" "$T/$d" 2>/dev/null | wc -l); say "  $d: $n differences"
done
say "-- packages (dpkg audit):"; chroot "$T" dpkg --audit 2>&1 | head -10 | sed 's/^/  /' | tee -a "$LOG" >/dev/null
for h in $T/home/*; do
  [ -d "$h" ] || continue; u=$(basename "$h"); say "-- user $u:"
  say "  autostart: $(ls $h/.config/autostart 2>/dev/null | tr '\n' ' ')"
  say "  picom configs: $(ls $h/.config/picom 2>/dev/null | tr '\n' ' ')"
  say "  settings.json: $(head -c 600 $h/.config/lmg/settings.json 2>/dev/null)"
  say "  migrated: $(head -c 400 $h/.config/lmg/migrated.json 2>/dev/null)"
  say "  saved session (restores old programs): $(ls $h/.cache/sessions 2>/dev/null | tr '\n' ' ')"
  say "  picom.log: $(tail -3 $h/.cache/lmg/picom.log 2>/dev/null | tr '\n' '|')"
  say "  .xsession-errors (last errors):"; grep -iE "error|fail|traceback|lmg|picom" $h/.xsession-errors 2>/dev/null | tail -8 | sed 's/^/    /' | tee -a "$LOG" >/dev/null
done
say "-- journal of the last boot (errors about the desktop):"
journalctl --directory="$T/var/log/journal" -b -1 -p err --no-pager 2>/dev/null | grep -iE "lmg|picom|lightdm|xfce|python|desktop" | tail -15 | sed 's/^/  /' | tee -a "$LOG" >/dev/null
umount /mnt/lmgchk

hr "3. The repair itself (same engine as the Repair app: files, packages, boot files, boot loader)"
python3 - "$DEV" <<'PY' 2>&1 | tee -a "$LOG"
import sys, repair_lib as R
last = [""]
def prog(p, k, t):
    s = "  %3d%%  %s %s" % (p, k, t)
    if s != last[0]: print(s, flush=True); last[0] = s
ok, msg = R.run_repair(sys.argv[1], prog, verify=True, rebuild_boot=True, allow_older=True)
print("REPAIR:", "OK" if ok else "FAILED - " + msg)
sys.exit(0 if ok else 2)
PY
RC=${PIPESTATUS[0]}

hr "3b. Damaged files of packages the USB image does not contain (programs you installed, drivers...): checked with the package database, re-installed (needs internet)"
python3 - "$DEV" <<'PY' 2>&1 | tee -a "$LOG"
import sys, os, re, subprocess, shutil
sys.path.insert(0, "/usr/lib/lmg")
import setup_upgrade as U
try: import repair_lib as R
except Exception as e: print("repair_lib:", e); sys.exit(1)
if not hasattr(R, "repair_packages"):      # the USB is older than this script: same logic here
    def parse_verify(out):
        bad = []
        for l in out.splitlines():
            parts = l.split()
            if not parts or not parts[-1].startswith("/"): continue
            flags = l[:l.rfind(parts[-1])]
            if " c " in " " + flags.strip() + " " and parts[0] != "missing": continue
            bad.append(parts[-1])
        return bad
    def owning(T, files):
        pk = set()
        for i in range(0, len(files), 150):
            out = subprocess.run(["chroot", T, "dpkg-query", "-S"] + files[i:i+150], capture_output=True, text=True).stdout
            for l in out.splitlines():
                if ": /" in l:
                    for n in l.split(": /")[0].split(","): pk.add(n.strip().split(":")[0])
        return sorted(pk)
    def repair_packages(T, progress=None):
        r = subprocess.run(["chroot", T, "dpkg", "--verify"], capture_output=True, text=True, timeout=1800)
        files = parse_verify(r.stdout); pk = owning(T, files) if files else []
        print("  damaged package files: %d" % len(files)); print("  files:", " ".join(files[:40]))
        print("  packages:", " ".join(pk))
        if not pk: return [], ""
        rs = T + "/etc/resolv.conf"
        if not os.path.exists(rs):
            try:
                if os.path.islink(rs): os.remove(rs)
                shutil.copy("/etc/resolv.conf", rs)
            except Exception: pass
        env = dict(os.environ, DEBIAN_FRONTEND="noninteractive", LC_ALL="C")
        subprocess.run(["chroot", T, "apt-get", "update"], capture_output=True, text=True, timeout=600, env=env)
        r = subprocess.run(["chroot", T, "apt-get", "install", "--reinstall", "-y", "--no-install-recommends", "-o", "Dpkg::Options::=--force-confmiss", "-o", "Dpkg::Options::=--force-confnew"] + pk, capture_output=True, text=True, timeout=3600, env=env)
        print("  apt rc=%d %s" % (r.returncode, (r.stderr or r.stdout)[-600:]))
        return pk, ("" if r.returncode == 0 else "reinstall failed")
else: repair_packages = R.repair_packages
mounted = U.mount_target(sys.argv[1]); T = U.TARGET
try:
    for round_ in (1, 2):
        pk, msg = repair_packages(T)
        print("  round %d: %d packages %s %s" % (round_, len(pk), "re-installed" if pk and not msg else "", msg))
        if not pk or msg: break
    try: import lmgupgrade as G; G.finish_packages(T)
    except Exception as e: print("  finish:", e)
finally: U.umount_target(mounted)
PY

hr "4. Per-user fixes + version label $VER"
python3 - "$DEV" "$VER" <<'PY' 2>&1 | tee -a "$LOG"
import sys, os, shutil, re, time, json, subprocess
import setup_upgrade as U, lmgupgrade as G
dev, ver = sys.argv[1], sys.argv[2]
mounted = U.mount_target(dev); T = U.TARGET
try:
    # (a) every user: the files an old home lacks (compositor, sidebar, first-run), never replacing existing ones
    for d in sorted(os.listdir(T + "/home")):
        h = os.path.join(T, "home", d)
        if not os.path.isdir(h): continue
        st = os.stat(h); fixed = []
        def give(src, dst):
            if os.path.exists(dst): return
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            for p in (dst, os.path.dirname(dst)):
                try: os.chown(p, st.st_uid, st.st_gid)
                except OSError: pass
            fixed.append(dst[len(h) + 1:])
        for sub in ("picom", "autostart"):
            s = T + "/etc/skel/.config/" + sub
            for n in (os.listdir(s) if os.path.isdir(s) else []): give(os.path.join(s, n), os.path.join(h, ".config", sub, n))
        # (b) stale state that keeps the old behaviour: saved session, migration record (so every migration runs again), failure markers
        for p in (".cache/sessions",):
            if os.path.exists(os.path.join(h, p)): shutil.rmtree(os.path.join(h, p), ignore_errors=True); fixed.append("removed " + p)
        m = os.path.join(h, ".config/lmg/migrated.json")
        if os.path.exists(m):
            shutil.copy2(m, m + ".before-fix"); os.remove(m); fixed.append("migrations will run again at the next sign-in")
        s = os.path.join(h, ".config/lmg/settings.json")
        try:
            j = json.load(open(s)); bad = {k: j[k] for k in ("desktop_folders", "sidebar_enabled", "light_mode") if j.get(k) in (False, True) and ((k != "light_mode" and j[k] is False) or (k == "light_mode" and j[k]))}
            if bad: print("  NOTE %s: settings switch things off:" % d, bad)
        except Exception: pass
        print("  user %s: %s" % (d, "; ".join(fixed) or "nothing missing"))
    U.queue_welcome(T); print("  welcome screen queued for every user")
    # (c) the version label, everywhere the system names itself
    for rel in ("usr/lib/os-release", "etc/os-release", "etc/lmg-release", "etc/issue", "etc/issue.net", "etc/motd"):
        p = os.path.join(T, rel)
        if os.path.islink(p) or not os.path.isfile(p): continue
        s = open(p, errors="replace").read(); o = s
        s = re.sub(r'(VERSION_ID=)"?[\d.]+"?', r'\1"%s"' % ver, s)
        s = re.sub(r'(VERSION=")[^"]*(")', r'\g<1>%s\2' % ver, s)
        s = re.sub(r'(LMG OS )\d+(\.\d+)*', r'\g<1>' + ver, s)
        s = re.sub(r'(PRETTY_NAME="LMG OS )[^"]*(")', r'\g<1>%s\2' % ver, s)
        if s != o: open(p, "w").write(s); print("  renamed in", rel)
    print("  version now:", G.current_version(T))
    subprocess.run(["chroot", T, "update-grub"], capture_output=True)
    print("  boot menu names refreshed")
    # (d) the report goes with the system
    os.makedirs(T + "/var/log", exist_ok=True); shutil.copy("/tmp/lmg-fix.log", T + "/var/log/lmg-fix.log")
finally:
    U.umount_target(mounted)
PY
hr "Finished (repair exit code $RC). Full report: /tmp/lmg-fix.log"
say "Now restart, sign in, and check: welcome screen, desktop folders, sidebar. Then run the upgrade."
