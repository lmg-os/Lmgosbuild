#!/bin/bash
# Runs inside a privileged debian:trixie container.
#   VARIANT=full (default): the main ISO (live session + installer) and, from the same file system, the files the online installer downloads
#   VARIANT=net           : the small online installer ISO (boots into the installer, downloads the system)
set -euo pipefail
cd /work
VARIANT=${VARIANT:-full}
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq live-build debootstrap squashfs-tools xorriso mtools dosfstools \
  syslinux syslinux-common isolinux syslinux-utils grub-pc-bin grub-efi-amd64-bin grub-efi-ia32-bin \
  ca-certificates gnupg fdisk zstd xz-utils python3 >/dev/null
lb --version || true
mkdir -p /work/out
rm -rf /work/build && mkdir -p /work/build && cd /work/build
cp -a /work/auto /work/config /work/build/
if [ "$VARIANT" = net ]; then
  # the online installer has its own package list and hooks, and only the files of the installer itself
  L=/work/build/config/includes.chroot_after_packages; N=/work/build/net-includes
  mkdir -p $N/usr/lib/lmg/bin $N/usr/share/lmg/oobe $N/usr/share/lmg/branding $N/usr/share/backgrounds/lmg $N/etc
  cp $L/usr/lib/lmg/{setup_engine,setup_disk,setup_server,setup_upgrade,setup_net,setup_auto,setup_gtk,lmg_setup,lmgupgrade}.py $N/usr/lib/lmg/
  cp $L/usr/lib/lmg/bin/lmg-installer-session $N/usr/lib/lmg/bin/
  cp -r $L/usr/share/lmg/setup-ui $N/usr/share/lmg/; rm -f $N/usr/share/lmg/setup-ui/index.html; cp -r $L/usr/share/lmg/oobe/fonts $N/usr/share/lmg/oobe/
  cp $L/usr/share/lmg/branding/logo-main.png $N/usr/share/lmg/branding/
  cp $L/usr/share/backgrounds/lmg/lmg-aurora.jpg $N/usr/share/backgrounds/lmg/
  mkdir -p $N/usr/share/icons; cp -a $L/usr/share/icons/LMG-Cursor $L/usr/share/icons/default $N/usr/share/icons/
  cp /work/config-net/release.json $N/etc/lmg-net.json 2>/dev/null || true
  echo net > $N/etc/lmg-variant
  rm -rf config/includes.chroot_after_packages config/packages.chroot config/hooks config/package-lists
  mkdir -p config/includes.chroot_after_packages config/hooks config/package-lists
  cp -a $N/. config/includes.chroot_after_packages/
  cp -a /work/config-net/hooks/. config/hooks/; cp -a /work/config-net/package-lists/. config/package-lists/
  # the kernel and initrd already sit next to the squashfs on the ISO: do not carry a second (incompressible) copy inside it
  export MKSQUASHFS_OPTIONS="-b 1048576 -Xdict-size 100% -Xbcj x86 -wildcards -e boot/vmlinuz* boot/initrd.img*"
fi
# --- reproducible build: a fixed timestamp for everything that embeds the build time ---
# (the same sources must give the same bytes, so that an update between two builds only carries the real changes)
export SOURCE_DATE_EPOCH=1767225600
export MKSQUASHFS_OPTIONS="${MKSQUASHFS_OPTIONS:-} -all-time $SOURCE_DATE_EPOCH -mkfs-time $SOURCE_DATE_EPOCH"
lb config
if [ "$VARIANT" = net ]; then
  sed -i 's/^LB_ISO_VOLUME=.*/LB_ISO_VOLUME="LMG_NET_INSTALL"/' config/binary
  sed -i 's/ persistence//; s/^\(LB_BOOTAPPEND_LIVE="[^"]*\)"/\1 lmg-installer"/' config/binary
fi
lb build 2>&1 | tee /work/out/build.log
iso=$(ls /work/build/*.iso | head -1)
name=LMG-OS-amd64.iso; [ "$VARIANT" = net ] && name=LMG-OS-net-amd64.iso
cp "$iso" "/work/out/$name"
cd /work/out && sha256sum "$name" > "$name.sha256"
if [ "${ISO_ONLY:-0}" = 1 ]; then ls -la /work/out; exit 0; fi   # test builds only need the ISO
if [ "$VARIANT" = full ]; then
  rm -rf /work/build/binary /work/build/cache /work/build/*.iso   # free disk space for the parts below
  # the same root file system, cut into downloadable parts (base + optional layers) with a manifest of sha256 sums
  ver=$(grep -oE '[0-9]+(\.[0-9]+)+' /work/build/chroot/etc/lmg-release 2>/dev/null | head -1); ver=${ver:-1.2}
  mkdir -p /work/out/net
  python3 /work/ci/make-net-assets.py /work/build/chroot /work/out/net "$ver" 2>&1 | tee /work/out/net-assets.log
fi
ls -la /work/out
