"""LMG Stop screen (the LMG answer to the Windows blue screen): finds out WHAT went wrong from the logs of the previous start, gives it a code and a
plain reason, and writes a report file. Pure functions (tested); the screen itself is bin/lmg-stop, the boot-time check is bin/lmg-crash-check."""
import json, os, re, subprocess, time

DIR = "/var/lib/lmg/crash"
PSTORE = "/sys/fs/pstore"

# (regex on the log, code, title, reason, what to do) - the first match wins, most serious first
RULES = [
    (r"VFS: Unable to mount root fs|Cannot open root device|not syncing: VFS", "LMG-STOP-0001", "ROOT_FILESYSTEM_NOT_FOUND",
     "The system could not find the disk it lives on (the start files do not match the disk, or the disk is not seen).",
     "Start LMG Repair from the boot menu or from the USB stick and choose Repair."),
    (r"/boot/vmlinuz.*not found|you need to load the kernel first|initrd.*not found|file '/boot/.*' not found", "LMG-STOP-0002", "BOOT_FILES_MISSING",
     "The start files (kernel or initrd) are missing from the disk.", "Start LMG Repair from the USB stick and choose Repair."),
    (r"Kernel panic|not syncing", "LMG-STOP-0003", "KERNEL_PANIC",
     "The core of the system hit an error it could not recover from.", "Restart. If it happens again, start LMG Repair and send the report file."),
    (r"EXT4-fs error|BTRFS.*error|XFS.*(corruption|error)|I/O error, dev|Buffer I/O error|blk_update_request: I/O error", "LMG-STOP-0004", "DISK_ERROR",
     "The disk reported read or write errors. The disk may be failing, or the file system is damaged.",
     "Copy your files to another drive now, then run Disk Health in the Control Panel and LMG Repair."),
    (r"Out of memory: Killed|oom-kill|Memory cgroup out of memory", "LMG-STOP-0005", "OUT_OF_MEMORY",
     "The computer ran out of memory and the system had to stop programs.", "Close programs you do not need; the Control Panel can add more swap."),
    (r"Oops:|BUG: |general protection fault|unable to handle (kernel|page)|Call Trace:", "LMG-STOP-0006", "KERNEL_ERROR",
     "A driver or the kernel made an invalid memory access.", "Update the system. If it repeats, a driver (graphics, Wi-Fi) is the usual cause."),
    (r"Machine check|mce:.*Hardware Error|Hardware Error|MCE", "LMG-STOP-0007", "HARDWARE_ERROR",
     "The processor or memory reported a hardware error.", "Run a memory test (memtest) and check the cooling of the computer."),
    (r"Fatal server error|Xorg.*(segfault|crashed)|X server.*(crash|terminated)|lightdm.*(failed|crash)", "LMG-STOP-0008", "GRAPHICS_FAILED",
     "The graphics system stopped working.", "Start with safe graphics from the LMG Repair options in the boot menu."),
    (r"emergency mode|Dependency failed for Local File Systems|You are in emergency mode", "LMG-STOP-0009", "EMERGENCY_MODE",
     "A disk listed in the start settings could not be mounted, so the system stopped in emergency mode.", "Start LMG Repair and choose Repair."),
]
UNKNOWN = ("LMG-STOP-00FF", "UNKNOWN_PROBLEM", "The last start did not end normally and the logs do not say why.", "Restart. If it repeats, keep the report file and send it to the LMG team.")

def classify(text):
    """-> (code, name, reason, advice, found) for a log text. found = False when nothing known was in it."""
    for rx, code, name, reason, advice in RULES:
        if re.search(rx, text or "", re.I): return code, name, reason, advice, True
    return UNKNOWN + (False,)

def clean_shutdown(text):
    """The previous start ended normally (the journal shows the shutdown) - then there is nothing to report, even if the screen is old."""
    return bool(re.search(r"Reached target.*(Shutdown|Reboot|Power-Off)|systemd-shutdown|Journal stopped|Shutting down\.", text or "", re.I))

def worth_showing(text):
    """A screen only for real problems (like Windows): a known serious error in the logs of the previous start. A power cut, a plain hard reset
    or a clean shutdown are not shown."""
    code, name, reason, advice, found = classify(text)
    return found

def make_report(text, code, name, reason, advice, when=None, version=""):
    when = when or time.strftime("%Y-%m-%d %H:%M:%S")
    lines = ["LMG OS problem report", "=====================", "Time:    " + when, "Code:    " + code, "Name:    " + name, "Reason:  " + reason, "Advice:  " + advice, "Version: " + version, "",
             "--- the last log lines before the problem ---"] + (text or "").splitlines()[-200:]
    return "\n".join(lines) + "\n"

def save_report(report, code, base=DIR):
    os.makedirs(base, exist_ok=True)
    path = os.path.join(base, "%s-%s.txt" % (time.strftime("%Y%m%d-%H%M%S"), code))
    with open(path, "w") as f: f.write(report)
    # keep the last 20 reports only
    names = sorted(n for n in os.listdir(base) if n.endswith(".txt"))
    for n in names[:-20]:
        try: os.remove(os.path.join(base, n))
        except OSError: pass
    return path

def _run(cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=40).stdout
    except Exception: return ""

def pstore_text(base=PSTORE):
    out = []
    try:
        for n in sorted(os.listdir(base)):
            if n.startswith("dmesg"):
                try: out.append(open(os.path.join(base, n), errors="replace").read())
                except OSError: pass
    except OSError: pass
    return "\n".join(out)

def previous_boot_text(run=_run, pstore=PSTORE):
    """Everything that tells why the previous start ended: the kernel's own crash dump (pstore), then the kernel and error lines of the previous boot."""
    parts = [pstore_text(pstore), run(["journalctl", "-b", "-1", "-k", "-n", "300", "--no-pager"]), run(["journalctl", "-b", "-1", "-p", "3", "-n", "200", "--no-pager"]),
             run(["journalctl", "-b", "-1", "-n", "30", "--no-pager"])]
    return "\n".join(p for p in parts if p)

def check_previous(run=_run, pstore=PSTORE, base=DIR, version=""):
    """Boot-time check. Returns the path of a new report when the previous start ended in a real problem, else None."""
    text = previous_boot_text(run, pstore)
    if not text: return None
    code, name, reason, advice, found = classify(text)
    if not found: return None
    path = save_report(make_report(text, code, name, reason, advice, version=version), code, base)
    with open(os.path.join(base, "pending.json"), "w") as f: json.dump({"report": path, "code": code, "name": name, "reason": reason, "advice": advice}, f)
    return path

def take_pending(base=DIR):
    p = os.path.join(base, "pending.json")
    try: d = json.load(open(p)); os.remove(p); return d
    except Exception: return None
