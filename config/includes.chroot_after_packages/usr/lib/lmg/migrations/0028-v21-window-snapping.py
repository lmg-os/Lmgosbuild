"""Dragging a window to the left, right or top edge tiles / maximises it (instead of moving it to the next workspace)."""
import subprocess


def migrate(ctx):
    for name, value in (("tile_on_move", "true"), ("wrap_windows", "false")):
        subprocess.run(["xfconf-query", "-c", "xfwm4", "-p", "/general/" + name, "-n", "-t", "bool", "-s", value], capture_output=True, timeout=10)
