# LMG OS (Logic Mind Grid) — Project Spec
Team: Minesword Team

## Instruction for Claude (first thing to do in a new chat)
1. Test internet access (deb.debian.org must resolve). 
2. Then start building, in this order:
   1) Transparent logos (PNG + SVG) from assets/
   2) live-build project structure (Debian 13 Trixie)
   3) Theme + XFCE config
   4) Sidebar
   5) Control Panel
   6) Calamares branding
   7) Build ISO and test boot (qemu if available)

## Base
- Debian 13 (Trixie), Linux kernel, XFCE
- ISO built with live-build, boots straight into Live session
- Installer: Calamares with custom branding, multilingual (incl. Persian), LUKS disk encryption, system language and keyboard layout chosen separately
- RAM target: under 1 GB idle, with a "Light mode" that disables animations/effects
- Security: firewall (UFW/nftables), AppArmor, LUKS
- Apps: native Linux apps + Wine/Bottles for Windows apps
- Persian fonts in ISO (Vazirmatn, Noto Sans Arabic); fcitx5/ibus for CJK input
- Keep ISO ~2 GB max; big language packs downloaded during install if online

## Visual identity
- Whole system theme: black + neon blue, with nice animations
- assets/logo-main-hexagon.png : main logo (boot, installer, About). Needs transparent PNG + SVG
- assets/logo-start-square.png  : Start button icon. Needs transparent PNG + SVG
- assets/wallpaper-mountain.png : default wallpaper (also login background)
- Neon glow on windows/taskbar buttons (GTK CSS box-shadow, Picom for window animations)

## Desktop
- ONLY ONE panel, at the bottom (remove XFCE default top panel)
- Layout: [Start] [Firefox] [Files] [Settings] [Terminal] | open apps | [tray] [clock] [Show Desktop]
- Every open-app button has a neon-blue border (stronger glow when active, dim when minimized)
- Desktop icons: "LMG OS Control Panel" always; "Install LMG OS" only in Live session (removed after install)

## Right sidebar (hot edge)
- Mouse to right edge -> panel slides in with animation; leaves -> slides out
- Top: small Settings icon (opens Control Panel) + PIN button
  - Pin keeps it open; Dock mode (reserves space, windows resize); option in Settings to choose Overlay vs Dock; pin state saved across reboots; pin icon glows when active
- Middle: 5 quick-launch apps (user-editable; default: browser, file manager, terminal, Control Panel, text editor)
- Below: live RAM + CPU usage graphs
- Bottom: Sign out, Restart, Shut down (with confirmation)
- Python + Qt (PySide6), small background app (~50-80 MB)

## LMG OS Control Panel (Python + PySide6)
- Layout: left sidebar 15% (module list, logo on top, "Minesword Team" + version at bottom), right content area 85%
- Modules:
  1. LMG Welcome   - intro to OS features, quick tour, install suggestion in Live mode
  2. LMG Update    - one-button apt update + upgrade with progress bar (pkexec/polkit)
  3. LMG RAM       - RAM usage, running apps, startup apps, task manager (RAM only)
  4. LMG Hardware  - full system specs like CPU-Z (lscpu, dmidecode, lspci, sensors)
  5. LMG Test      - system health check (SMART, firewall, services, updates)
  6. LMG Disk      - cleanup (show list + sizes, ask confirmation) and speed test
  7. LMG Settings  - complete, very user-friendly settings (theme, wallpaper, sound, network, display, language, light mode, sidebar mode)
  8. LMG Gaming    - toggle: close extra apps (with whitelist), CPU governor performance, GPU performance, GameMode; fully reversible
- Multilingual UI from the start (separate translation files), RTL support (mirror layout for Persian)

## Honest notes / risks
- Firefox is the heaviest default app (300-600 MB); Light mode may suggest a lighter browser
- Never write custom partitioning code; use Calamares
- Gaming mode must never kill system-critical processes
- Disk cleanup must always ask before deleting
