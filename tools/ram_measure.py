#!/usr/bin/env python3
"""Boot an ISO in QEMU, wait for the live desktop, open a terminal with the keyboard and dump memory use to the serial port."""
import json, os, re, socket, subprocess, sys, time

ISO, NAME, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
WAIT = int(os.environ.get("WAIT", "240"))
RAM, CPUS = 4096, 2
os.makedirs(OUT, exist_ok=True)
for f in ("/tmp/mon", "/tmp/serial.txt"):
    if os.path.exists(f): os.remove(f)

subprocess.run(["sudo", "qemu-system-x86_64", "-enable-kvm", "-cpu", "host", "-m", str(RAM), "-smp", str(CPUS), "-cdrom", ISO, "-boot", "d",
                "-vga", "std", "-display", "none", "-monitor", "unix:/tmp/mon,server,nowait", "-serial", "file:/tmp/serial.txt",
                "-netdev", "user,id=n", "-device", "virtio-net-pci,netdev=n", "-usb", "-device", "usb-tablet", "-daemonize"], check=True)
time.sleep(3); subprocess.run(["sudo", "chmod", "666", "/tmp/mon", "/tmp/serial.txt"])
mon = socket.socket(socket.AF_UNIX); mon.connect("/tmp/mon"); mon.settimeout(5)
def cmd(c):
    mon.sendall((c + "\n").encode()); time.sleep(0.15)
    try: mon.recv(65536)
    except Exception: pass
def shot(name):
    cmd("screendump /tmp/s.ppm"); time.sleep(1); subprocess.run(["sudo", "chmod", "644", "/tmp/s.ppm"])
    subprocess.run(["convert", "/tmp/s.ppm", f"{OUT}/{name}.png"])
SPECIAL = {"[": "bracket_left", "]": "bracket_right", "(": "shift-9", ")": "shift-0", "{": "shift-bracket_left", "}": "shift-bracket_right", "^": "shift-6", "<": "shift-comma", "!": "shift-1", "\\": "backslash", "%": "shift-5", " ": "spc", "\n": "ret", "-": "minus", "/": "slash", ">": "shift-dot", "|": "shift-backslash", '"': "shift-apostrophe", "'": "apostrophe",
           ".": "dot", ",": "comma", ";": "semicolon", "=": "equal", "_": "shift-minus", "$": "shift-4", "&": "shift-7", "*": "shift-8", ":": "shift-semicolon"}
def typ(s):
    for ch in s:
        k = SPECIAL.get(ch) or (("shift-" + ch.lower()) if ch.isupper() else ch)
        cmd("sendkey " + k)

time.sleep(12); cmd("sendkey ret")             # boot menu default entry
t0 = time.time()
for t in (60, 120, 180):
    if t < WAIT: time.sleep(max(0, t0 + t - time.time())); shot(f"{NAME}-t{t}")
time.sleep(max(0, t0 + WAIT - time.time()))
shot(f"{NAME}-desktop")
if NAME == "zorin":      # the live image first asks "Try or Install": closing that window = Try
    cmd("sendkey tab"); time.sleep(1); cmd("sendkey ret"); time.sleep(25); shot(f"{NAME}-after-try")
if NAME == "lmg":        # LMG OS has no Ctrl+Alt+T: open the start menu (Ctrl+Esc), search and run the terminal
    cmd("sendkey ctrl-esc"); time.sleep(3); typ("terminal"); time.sleep(2); cmd("sendkey ret"); time.sleep(5)
else:
    cmd("sendkey ctrl-alt-t")
time.sleep(8)
shot(f"{NAME}-terminal")
typ('echo demo | sudo -S sh -c "echo MEMSTART > /dev/ttyS0; free -m > /dev/ttyS0; ps -eo rss,comm --sort=-rss | head -12 > /dev/ttyS0; echo MEMEND > /dev/ttyS0"\n')
time.sleep(10); shot(f"{NAME}-after-command")
typ("echo demo | sudo -S sh -c 'echo PSSSTART > /dev/ttyS0; ps -eo pss,rss,comm --sort=-rss | head -45 > /dev/ttyS0 2>&1; ps -eo rss,comm --sort=-rss | head -45 > /dev/ttyS0; echo PSSEND > /dev/ttyS0'\n")
time.sleep(15); shot(f"{NAME}-after-pss")
cmd("quit"); time.sleep(2)

txt = open("/tmp/serial.txt", errors="replace").read()
m = re.search(r"Mem:\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)", txt)
res = {"name": NAME, "iso": os.environ.get("ISO_NAME", os.path.basename(ISO)), "vm": f"{RAM} MB RAM, {CPUS} CPUs, KVM", "wait_s": WAIT}
if m:
    total, used, free, shared, cache, avail = map(int, m.groups())
    res.update(total_mb=total, used_mb=used, available_mb=avail, in_use_mb=total - avail, shared_mb=shared)
else:
    res["error"] = "could not read memory (terminal did not open or sudo asked for a password); see the screenshots"
res["serial_tail"] = txt[-1500:]
pm = re.search(r"PSSSTART(.*?)PSSEND", txt, re.S)
if pm:
    rows = []
    for ln in pm.group(1).strip().splitlines():
        q = ln.split()
        if len(q) >= 3 and q[0].isdigit() and q[1].isdigit(): rows.append((int(q[0]), int(q[1]), q[2]))
    agg = {}
    for pss, rss, n in rows:
        c = agg.setdefault(n, [0, 0]); c[0] += pss; c[1] += rss
    res["pss_top_kb"] = sorted(([n, v[0], v[1]] for n, v in agg.items()), key=lambda x: -x[1])[:25]
    res["pss_raw"] = pm.group(1)[:3000]
json.dump(res, open(f"{OUT}/{NAME}.json", "w"), indent=1)
print(json.dumps(res, indent=1))
