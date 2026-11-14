# LMG OS (Logic Mind Grid)

Light, secure, neon-blue desktop for older computers. Debian 13 + XFCE, by **Minesword Team**.

> Beta software. Please back up your data before installing.

## Features
- Black + neon-blue theme, single bottom taskbar, slide-in sidebar (pin / dock)
- **LMG OS Control Panel**: Update, RAM, Hardware, Test, Disk, Settings, Gaming
- **LMG Update**: downloads everything first, asks, then restarts and installs before the desktop starts; one-click **restore previous version**
- Windows programs: double-click an `.exe` / `.msi` (runs through Wine in Windows 10 mode)
- English and Persian everywhere; switch from the taskbar language button
- Wide hardware support (AMD / Intel / NVIDIA GPUs, Wi-Fi, Bluetooth, Android / iPhone)
- zram + earlyoom for computers with little RAM; Calamares installer with disk encryption

## Get it
Download the ISO and its `.sha256` file from **Releases**. Check it:
```
sha256sum -c LMG-OS-amd64.iso.sha256
```
Write it to a USB stick with **Rufus (DD mode)**, balenaEtcher, or `dd`. Boot it, user `live`, password `live`.
If the screen stays black, choose **LMG OS Live (safe graphics)**.

Minimum: 64-bit CPU, 2 GB RAM, 15 GB disk.

## Build it yourself
The ISO is built by GitHub Actions (`.github/workflows/build-iso.yml`) using `live-build` in a `debian:trixie` container.

## License
Code: GPL-3.0-or-later (`LICENSE`). Artwork: CC BY-SA 4.0. Third-party components keep their own licenses — see `NOTICE.md`.
LMG OS is not affiliated with Debian or Microsoft.

## Report a problem
Open an issue and include: your computer model, what you did, and a photo of the error.
