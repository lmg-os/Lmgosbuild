#!/bin/bash
# Fast checks (run in a debian:trixie container): package names resolve, XML/Python/shell are valid.
set -u
cd "$(dirname "$0")/.."
fail=0
echo "== enabling all components"
sed -i 's/^Components: main$/Components: main contrib non-free non-free-firmware/' /etc/apt/sources.list.d/debian.sources 2>/dev/null
apt-get update -qq >/dev/null 2>&1 || { echo "apt update failed"; exit 1; }
echo "== package names"
pk=$(grep -v '^\s*#' config/package-lists/lmg.list.chroot | grep -v '^\s*$')
for p in $pk calamares calamares-settings-debian; do
  if ! apt-cache show "$p" >/dev/null 2>&1; then echo "MISSING PACKAGE: $p"; fail=1; fi
done
echo "== dependency resolution (dry run)"
apt-get install -s --no-install-recommends $pk calamares calamares-settings-debian > /tmp/dry.log 2>&1 || { echo "dry-run failed:"; tail -25 /tmp/dry.log; fail=1; }
echo "== local .deb packages (config/packages.chroot) resolve against Debian"
for d in config/packages.chroot/*.deb; do apt-get install -s --no-install-recommends "./$d" > /tmp/deb.log 2>&1 || { echo "cannot install $d:"; tail -15 /tmp/deb.log; fail=1; }; done
echo "== python / shell / xml"
apt-get install -y -qq python3 libxml2-utils gettext ntfs-3g >/dev/null 2>&1
op=$(python3 -c "import sys; sys.path.insert(0,'config/includes.chroot_after_packages/usr/lib/lmg/office'); import office_core as O; print(' '.join(O.PACKAGES))")
apt-get install -s --no-install-recommends $op > /tmp/office-pk.log 2>&1 || { echo "Minesword Office engine packages cannot be installed:"; tail -15 /tmp/office-pk.log; fail=1; }
python3 -m py_compile $(find config -name '*.py') config/includes.chroot_after_packages/usr/lib/lmg/bin/lmg-helper config/includes.chroot_after_packages/usr/lib/lmg/bin/lmg-make-xfwm-theme config/includes.chroot_after_packages/usr/lib/lmg/bin/lmg-offline-update config/includes.chroot_after_packages/usr/lib/lmg/bin/lmg-sound-daemon config/includes.chroot_after_packages/usr/lib/lmg/bin/lmg-sound-watch config/includes.chroot_after_packages/usr/lib/lmg/bin/lmg-usb-guard config/includes.chroot_after_packages/usr/lib/lmg/bin/lmg-usb-ui || fail=1
for f in config/hooks/live/*.hook.chroot auto/config auto/clean config/includes.chroot_after_packages/usr/local/bin/*; do bash -n "$f" 2>&1 || fail=1; done
xmllint --noout $(find config -name '*.xml' -o -name '*.policy') || fail=1
python3 -c "import json,glob;[json.load(open(f)) for f in glob.glob('config/**/*.json',recursive=True)]" || fail=1
echo "== update engine integration test (fake apt/dpkg)"
python3 tests/test_update.py || fail=1
echo "== upgrade tests"
python3 tests/test_upgrade.py || fail=1
python3 tests/test_migrate.py || fail=1
python3 tests/test_fabidi.py | tee /tmp/fabidi.out; grep -q "^fabidi ok (with msgfmt)" /tmp/fabidi.out || { echo "FA BIDI TEST FAILED"; fail=1; }
python3 tests/test_services.py || fail=1
python3 tests/test_games.py || fail=1
python3 -W ignore tests/test_taskbar.py 2>&1 | tail -3 | grep -q "^OK$" || { echo "TASKBAR TEST FAILED"; fail=1; }
python3 -W ignore tests/test_game_library.py 2>&1 | tail -3 | grep -q "^OK$" || { echo "GAME LIBRARY TEST FAILED"; fail=1; }
python3 -W ignore tests/test_game_watch.py 2>&1 | tail -1 | grep -q "^OK$" || { echo "GAME WATCH TEST FAILED"; fail=1; }
python3 tests/test_wine_fix.py 2>&1 | tail -1 | grep -q "^wine fix ok$" || { echo "WINE FIX TEST FAILED"; fail=1; }
python3 -W ignore tests/test_sidebar_layout.py 2>&1 | tail -3 | grep -q "^OK$" || { echo "SIDEBAR LAYOUT TEST FAILED"; fail=1; }
python3 tests/test_face.py || fail=1
python3 tests/test_office.py || fail=1
python3 tests/test_devices.py 2>&1 | tail -3 | grep -q "^OK$" || { echo "DEVICE DRIVER TEST FAILED"; fail=1; }
python3 tests/test_store.py 2>&1 | tail -2 | tee /tmp/store.out
grep -q "^store ok" /tmp/store.out || { echo "LMG STORE TEST FAILED"; fail=1; }
python3 tests/test_dfolders.py | grep -q "dfolders ok" || { echo "DESKTOP FOLDERS MODEL TEST FAILED"; fail=1; }
echo "== USB guard tests"
python3 tests/test_usbguard.py || fail=1
echo "== i18n: same keys in every language"
python3 - <<'PY' || fail=1
import json, glob
d = {f: set(json.load(open(f))) for f in glob.glob("config/**/i18n/*.json", recursive=True)}
base = max(d.values(), key=len)
bad = {f: sorted(base ^ k)[:5] for f, k in d.items() if k != base}
print("i18n mismatch:", bad) if bad else print("i18n ok", {f.split('/')[-1]: len(k) for f, k in d.items()})
raise SystemExit(1 if bad else 0)
PY
echo "== update screen viewer (WebKitGTK, no Firefox): renders the page?"
apt-get install -y -qq gir1.2-webkit2-4.1 python3-gi gir1.2-gtk-3.0 xvfb xauth imagemagick x11-xserver-utils >/dev/null 2>&1
rm -rf /tmp/ui && cp -r config/includes.chroot_after_packages/usr/share/lmg/update-ui /tmp/ui
echo '{"scene":"gears","sub":"Defragmenting 40/120","caption":null}' > /tmp/ui/status.json
mkdir -p out
cat > /tmp/viewtest.sh <<'VT'
cd /tmp/ui && python3 -m http.server 8765 --bind 127.0.0.1 >/dev/null 2>&1 &
SRV=$!
sleep 1
python3 /work/config/includes.chroot_after_packages/usr/lib/lmg/update_view.py http://127.0.0.1:8765/ > /tmp/view.log 2>&1 &
V=$!
sleep 12
if kill -0 $V 2>/dev/null; then echo "viewer alive"; else echo "VIEWER EXITED"; cat /tmp/view.log; fi
import -window root /work/out/update-view.png 2>/dev/null
kill $V $SRV 2>/dev/null
VT
xvfb-run -a -s "-screen 0 1280x720x24" bash /tmp/viewtest.sh 2>&1 | tail -5
echo "== LMG Connector: server end to end + window"
apt-get install -y -qq openssl python3-qrcode >/dev/null 2>&1
python3 tests/test_hangwatch.py 2>&1 | tail -3 | grep -q "^OK$" || { echo "hang watch logic test failed"; python3 tests/test_hangwatch.py; exit 1; }
python3 tests/test_triggerfix.py 2>&1 | tail -3 | grep -q "^OK$" || { echo "dpkg trigger fix test failed"; python3 tests/test_triggerfix.py; exit 1; }
python3 tests/test_xfwm_xpm.py | grep -q "^xpm ok$" || { echo "xfwm xpm test failed"; python3 tests/test_xfwm_xpm.py; exit 1; }
python3 tests/test_hud.py | grep -q "^hud ok$" || { echo "hud test failed"; python3 tests/test_hud.py; exit 1; }
python3 tests/test_shotlib.py | grep -q "^shot ok$" || { echo "shot test failed"; python3 tests/test_shotlib.py; exit 1; }
python3 tests/test_look_engine.py | grep -q "^look ok$" || { echo "look engine test failed"; python3 tests/test_look_engine.py; exit 1; }
python3 -W ignore tests/test_recovery.py 2>&1 | tail -3 | grep -q "^recovery ok$" || { echo "recovery test failed"; python3 -W ignore tests/test_recovery.py; exit 1; }
python3 tests/test_verify_multiarch.py || fail=1
python3 tests/test_ntfs.py || fail=1
python3 tests/test_bootfiles.py || fail=1
python3 tests/test_stop.py | grep -q "^stop ok$" || { echo "STOP SCREEN LIB TEST FAILED"; fail=1; }
python3 tests/test_scan.py | grep -q "^scan ok$" || { echo "BACKUP SCAN TEST FAILED"; fail=1; }
python3 -W ignore tests/test_connector.py 2>&1 | tail -30 | tee /tmp/cn.out
grep -q "^OK$" /tmp/cn.out || { echo "LMG CONNECTOR SERVER TEST FAILED"; fail=1; }
xvfb-run -a -s "-screen 0 1280x720x24" python3 tests/smoke_connector_gui.py 2>&1 | tail -3 | tee /tmp/cng.out
grep -q "connector gui ok" /tmp/cng.out || { echo "LMG CONNECTOR WINDOW FAILED"; fail=1; }
echo "== LMG Driver"
apt-get install -y -qq python3-psutil python3-cairo wmctrl >/dev/null 2>&1
python3 -W ignore tests/test_services_extra.py 2>&1 | tail -3 | grep -q "^OK$" || { echo "SERVICES EXTRA TEST FAILED"; fail=1; }
xvfb-run -a -s "-screen 0 1280x720x24" python3 tests/smoke_taskmgr_gui.py 2>&1 | tail -4 | tee /tmp/tmg.out
grep -q "taskmgr gui ok" /tmp/tmg.out || { echo "TASK MANAGER WINDOW FAILED"; fail=1; }
python3 tests/test_taskmgr_data.py | grep -q "taskmgr data ok" || { echo "TASK MANAGER DATA TEST FAILED"; fail=1; }
xvfb-run -a -s "-screen 0 1280x720x24" python3 tests/smoke_customize_gui.py 2>&1 | tail -4 | tee /tmp/cust.out
grep -q "customize gui ok" /tmp/cust.out || { echo "LMG CUSTOMIZE WINDOW FAILED"; fail=1; }
xvfb-run -a -s "-screen 0 1280x720x24" python3 tests/smoke_repair_gui.py 2>&1 | tail -4 | tee /tmp/rep.out
grep -q "repair gui ok" /tmp/rep.out || { echo "LMG REPAIR WINDOW FAILED"; fail=1; }
python3 tests/test_driver.py 2>&1 | tail -3 | tee /tmp/drv.out
grep -q "^OK$" /tmp/drv.out || { echo "LMG DRIVER LOGIC TEST FAILED"; fail=1; }
python3 tests/test_wine_drives.py 2>&1 | tail -3 | grep -q "^OK$" || { echo "WINE DRIVE MAPPING TEST FAILED"; fail=1; }
xvfb-run -a -s "-screen 0 1280x720x24" python3 tests/smoke_driver_ui.py 2>&1 | tail -6 | tee /tmp/drvui.out
grep -q "driver ui ok" /tmp/drvui.out || { echo "LMG DRIVER WINDOWS FAILED"; fail=1; }
xvfb-run -a -s "-screen 0 1280x720x24" python3 tests/smoke_face_gui.py 2>&1 | tail -4 | tee /tmp/face.out
grep -q "face gui ok" /tmp/face.out || { echo "FACE LOCK WINDOW FAILED"; fail=1; }
for ol in en fa; do xvfb-run -a -s "-screen 0 1280x720x24" python3 tests/smoke_office_gui.py $ol 2>&1 | tail -4 | tee /tmp/office.out
grep -q "office gui ok" /tmp/office.out || { echo "MINESWORD OFFICE WINDOW FAILED ($ol)"; fail=1; }; done
echo "== first-run welcome"
python3 tests/test_oobe.py 2>&1 | tail -3 | tee /tmp/oobe.out
grep -q "^oobe ok" /tmp/oobe.out || { echo "FIRST-RUN WELCOME SERVER TEST FAILED"; fail=1; }
xvfb-run -a -s "-screen 0 1280x720x24" python3 tests/smoke_oobe.py 2>&1 | tail -6 | tee /tmp/oobes.out
grep -q "oobe smoke ok" /tmp/oobes.out || { echo "FIRST-RUN WELCOME WINDOW FAILED"; fail=1; }
echo "== Minesword Services: every page builds"
xvfb-run -a -s "-screen 0 1280x720x24" python3 tests/smoke_services.py 2>&1 | tail -4 | tee /tmp/svc.out
grep -q "services smoke ok" /tmp/svc.out || { echo "MINESWORD SERVICES FAILED TO BUILD"; fail=1; }
if [ -f out/update-view.png ]; then
  mean=$(convert out/update-view.png -colorspace Gray -format "%[fx:mean]" info:)
  echo "screenshot brightness: $mean"
  awk "BEGIN{exit !($mean > 0.004)}" || { echo "UPDATE VIEWER SHOWS A BLACK SCREEN"; fail=1; }
else
  echo "UPDATE VIEWER: no screenshot"; fail=1
fi
echo "== picom config parse"
apt-get install -y -qq picom xvfb xauth >/dev/null 2>&1
for c in config/includes.chroot_after_packages/etc/skel/.config/picom/*.conf; do
  xvfb-run -a picom --config "$c" --diagnostics > /tmp/picom.out 2>&1
  if grep -qiE "failed to parse|syntax error|unknown (option|preset|trigger)|invalid|error" /tmp/picom.out | grep -viE "libEGL"; then :; fi
  if grep -iE "failed to parse|syntax error|unknown|invalid|not found in" /tmp/picom.out | grep -viE "libEGL"; then echo "PICOM CONFIG ERROR: $c"; cat /tmp/picom.out | tail -8; fail=1; else echo "picom config parsed: $c"; fi
done
picom --version
[ $fail -eq 0 ] && echo "VALIDATION OK" || echo "VALIDATION FAILED"
exit $fail
