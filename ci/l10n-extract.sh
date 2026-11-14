#!/bin/bash
# Runs in debian:trixie: for each program of the LMG desktop, lists the strings that still have NO Persian translation.
# Output: out/l10n/<source-package>/<domain>.todo.po (untranslated + fuzzy entries, msgid only is what matters) and out/l10n/SUMMARY.txt
set -u
mkdir -p /work/out/l10n /tmp/src; cd /tmp/src
sed -i 's/^Types: deb$/Types: deb deb-src/' /etc/apt/sources.list.d/debian.sources 2>/dev/null || true
apt-get update -qq >/dev/null 2>&1
apt-get install -y -qq dpkg-dev gettext xz-utils >/dev/null 2>&1
PKGS="xfce4-panel thunar xfce4-settings xfdesktop4 xfwm4 xfce4-terminal mousepad xfce4-session xfce4-power-manager xfce4-notifyd xfce4-appfinder xfce4-screenshooter xfce4-taskmanager xfce4-pulseaudio-plugin xfce4-whiskermenu-plugin xfce4-xkb-plugin ristretto thunar-volman tumbler exo libxfce4ui libxfce4util garcon lightdm-gtk-greeter galculator blueman network-manager-applet xfce4-screensaver"
: > /work/out/l10n/SUMMARY.txt
for p in $PKGS; do
  mkdir -p "$p"; ( cd "$p" && apt-get source -q --download-only "$p" >/dev/null 2>&1 && dpkg-source -x ./*.dsc x >/dev/null 2>&1 ) || { echo "$p: source not available" >> /work/out/l10n/SUMMARY.txt; continue; }
  for pot in $(find "$p/x" -path '*/po/*.pot' -o -path '*/po-*/*.pot' | head -20); do
    d=$(dirname "$pot"); dom=$(basename "$pot" .pot); fa=""
    for c in "$d/fa.po" "$d/fa_IR.po"; do [ -f "$c" ] && fa="$c" && break; done
    mkdir -p "/work/out/l10n/$p"
    if [ -n "$fa" ]; then msgmerge -q --no-fuzzy-matching "$fa" "$pot" -o /tmp/m.po 2>/dev/null || cp "$pot" /tmp/m.po; else cp "$pot" /tmp/m.po; fi
    msgattrib --untranslated --no-obsolete /tmp/m.po > "/work/out/l10n/$p/$dom.todo.po" 2>/dev/null
    tot=$(msgattrib --no-obsolete /tmp/m.po 2>/dev/null | grep -c '^msgid ') ; todo=$(grep -c '^msgid ' "/work/out/l10n/$p/$dom.todo.po")
    echo "$p/$dom: untranslated $((todo>0?todo-1:0)) of $((tot>0?tot-1:0)) (existing fa.po: ${fa:-none})" >> /work/out/l10n/SUMMARY.txt
  done
done
cat /work/out/l10n/SUMMARY.txt
