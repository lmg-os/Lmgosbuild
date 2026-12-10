"""Gives memory back to the system. A long-running GTK program builds up garbage and freed-but-held heap while it starts up (and after
big redraws); this releases it. Nothing visible changes. Use: lowmem.start()  (needs a running GLib main loop)."""
import ctypes, gc
from gi.repository import GLib

_libc = None
def trim():
    """Collect Python garbage and ask the C allocator to return free heap pages to the kernel."""
    global _libc
    try:
        gc.collect()
        if _libc is None: _libc = ctypes.CDLL("libc.so.6")
        _libc.malloc_trim(0)
    except Exception: pass
    return True

def start(first=15, every=300):
    """One cleanup soon after start-up (when the start-up garbage exists), then every few minutes."""
    GLib.timeout_add_seconds(first, lambda: (trim(), GLib.timeout_add_seconds(every, trim), False)[2])
