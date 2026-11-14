#!/usr/bin/env python3
"""Generate the LMG-Neon icon theme (light SVGs: dark body + neon blue outline)."""
import os
OUT = "config/includes.chroot_after_packages/usr/share/icons/LMG-Neon"
N, C, D = "#1e90ff", "#00d0ff", "#0b1424"
HEAD = '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient></defs>' % (C, N)
def svg(body): return HEAD + body + "</svg>"
S = 'fill="%s" stroke="url(#g)" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"' % D
L = 'fill="none" stroke="url(#g)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"'
def page(extra=""): return svg(f'<path d="M16 7h22l12 12v36a2 2 0 0 1-2 2H16a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2z" {S}/><path d="M38 7v12h12" {L}/>{extra}')
ICONS = {
 "places/folder": svg(f'<path d="M6 14a3 3 0 0 1 3-3h16l6 7h24a3 3 0 0 1 3 3v28a3 3 0 0 1-3 3H9a3 3 0 0 1-3-3z" {S}/><path d="M6 25h52" {L}/>'),
 "places/user-home": svg(f'<path d="M8 32 32 10l24 22" {L}/><path d="M14 30v24h12V40h12v14h12V30" {S}/>'),
 "places/user-desktop": svg(f'<rect x="6" y="9" width="52" height="34" rx="4" {S}/><path d="M22 54h20M32 43v11" {L}/>'),
 "places/user-trash": svg(f'<path d="M14 18h36l-3 36a3 3 0 0 1-3 3H20a3 3 0 0 1-3-3z" {S}/><path d="M10 18h44M25 18v-5h14v5M26 26v22M38 26v22" {L}/>'),
 "places/folder-remote": svg(f'<path d="M6 14a3 3 0 0 1 3-3h16l6 7h24a3 3 0 0 1 3 3v28a3 3 0 0 1-3 3H9a3 3 0 0 1-3-3z" {S}/><circle cx="32" cy="38" r="9" {L}/><path d="M23 38h18M32 29c-5 6-5 12 0 18M32 29c5 6 5 12 0 18" {L}/>'),
 "devices/drive-harddisk": svg(f'<rect x="6" y="20" width="52" height="26" rx="5" {S}/><circle cx="48" cy="33" r="3" fill="{C}"/><path d="M14 33h20" {L}/>'),
 "devices/drive-removable-media": svg(f'<rect x="12" y="22" width="40" height="20" rx="4" {S}/><circle cx="44" cy="32" r="2.5" fill="{C}"/><path d="M52 28v8" {L}/>'),
 "devices/computer": svg(f'<rect x="8" y="10" width="48" height="32" rx="4" {S}/><path d="M20 54h24M32 42v12" {L}/>'),
 "mimetypes/text-x-generic": page(f'<path d="M22 32h20M22 40h20M22 48h12" {L}/>'),
 "mimetypes/application-x-executable": page(f'<path d="M26 32l-6 8 6 8M38 32l6 8-6 8" {L}/>'),
 "mimetypes/image-x-generic": page(f'<circle cx="26" cy="34" r="4" fill="{C}"/><path d="M18 52l10-10 6 6 6-8 8 12" {L}/>'),
 "mimetypes/audio-x-generic": page(f'<path d="M30 52V34l12-3v16" {L}/><circle cx="26" cy="52" r="4" {S}/><circle cx="38" cy="48" r="4" {S}/>'),
 "mimetypes/video-x-generic": page(f'<path d="M26 32l14 9-14 9z" fill="{C}" stroke="none"/>'),
 "mimetypes/package-x-generic": page(f'<path d="M32 7v14M26 28h12M26 36h12M26 44h12" {L}/>'),
 "mimetypes/application-pdf": page(f'<path d="M22 44c4-14 8-14 8 0s8-6 12-2" {L}/>'),
 "apps/system-file-manager": svg(f'<rect x="8" y="10" width="48" height="44" rx="5" {S}/><path d="M8 22h48M18 32h14M18 40h22" {L}/>'),
 "apps/utilities-terminal": svg(f'<rect x="6" y="10" width="52" height="44" rx="5" {S}/><path d="M16 26l9 8-9 8M30 44h14" {L}/>'),
 "apps/preferences-system": svg(f'<circle cx="32" cy="32" r="9" {L}/><path d="M32 7v8M32 49v8M7 32h8M49 32h8M14 14l6 6M44 44l6 6M14 50l6-6M44 20l6-6" {L}/>'),
 "apps/web-browser": svg(f'<circle cx="32" cy="32" r="24" {S}/><path d="M8 32h48M32 8c-12 12-12 36 0 48M32 8c12 12 12 36 0 48" {L}/>'),
 "apps/text-editor": svg(f'<rect x="10" y="8" width="38" height="48" rx="4" {S}/><path d="M18 22h22M18 30h22M18 38h12" {L}/><path d="M44 50l14-14 4 4-14 14-6 2z" fill="{C}" stroke="none"/>'),
 "apps/accessories-text-editor": svg(f'<rect x="10" y="8" width="38" height="48" rx="4" {S}/><path d="M18 22h22M18 30h22M18 38h12" {L}/>'),
}
def main():
    sizes = ["places", "devices", "mimetypes", "apps"]
    for key, content in ICONS.items():
        d, name = key.split("/")
        os.makedirs(f"{OUT}/scalable/{d}", exist_ok=True)
        open(f"{OUT}/scalable/{d}/{name}.svg", "w").write(content)
    # aliases
    alias = {"places/inode-directory": "places/folder", "places/folder-open": "places/folder", "apps/org.xfce.terminal": "apps/utilities-terminal",
             "apps/org.xfce.thunar": "apps/system-file-manager", "apps/thunar": "apps/system-file-manager", "apps/xfce4-terminal": "apps/utilities-terminal",
             "apps/mousepad": "apps/text-editor", "apps/org.xfce.mousepad": "apps/text-editor", "apps/preferences-desktop": "apps/preferences-system",
             "mimetypes/text-plain": "mimetypes/text-x-generic", "mimetypes/application-x-sharedlib": "mimetypes/application-x-executable",
             "places/inode-directory": "places/folder", "devices/media-removable": "devices/drive-removable-media"}
    for a, b in alias.items():
        d, name = a.split("/"); os.makedirs(f"{OUT}/scalable/{d}", exist_ok=True)
        open(f"{OUT}/scalable/{d}/{name}.svg", "w").write(open(f"{OUT}/scalable/{b.split('/')[0]}/{b.split('/')[1]}.svg").read())
    dirs = ",".join(f"scalable/{s}" for s in sizes)
    idx = f"""[Icon Theme]
Name=LMG-Neon
Comment=LMG OS neon icon theme
Inherits=Adwaita,hicolor
Directories={dirs}

"""
    ctx = {"places": "Places", "devices": "Devices", "mimetypes": "MimeTypes", "apps": "Applications"}
    for s in sizes:
        idx += f"[scalable/{s}]\nSize=64\nMinSize=16\nMaxSize=512\nContext={ctx[s]}\nType=Scalable\n\n"
    open(f"{OUT}/index.theme", "w").write(idx)
    print(len(ICONS), "icons +", len(alias), "aliases")
main()
