"""Dynamic tiling engine (binary space partition, like Hyprland's dwindle layout). Pure Python, no X: tested anywhere.
A new window splits the window that has focus; closing one gives its room to its neighbour; every split has a ratio you can drag or move with the keyboard."""

class Leaf:
    def __init__(self, win): self.win = win
class Split:
    def __init__(self, d, a, b, ratio=0.5): self.d, self.a, self.b, self.ratio = d, a, b, ratio   # d: "v" = side by side, "h" = stacked

def leaves(n):
    if n is None: return []
    return [n.win] if isinstance(n, Leaf) else leaves(n.a) + leaves(n.b)

def node_rects(n, area, g, out=None):
    """[(node, (x, y, w, h))] for every node of the tree inside area; g = gap between the two halves of a split."""
    out = [] if out is None else out
    if n is None: return out
    out.append((n, area))
    if isinstance(n, Split):
        x, y, w, h = area
        if n.d == "v":
            lw = max(1, int((w - g) * n.ratio)); node_rects(n.a, (x, y, lw, h), g, out); node_rects(n.b, (x + lw + g, y, w - lw - g, h), g, out)
        else:
            lh = max(1, int((h - g) * n.ratio)); node_rects(n.a, (x, y, w, lh), g, out); node_rects(n.b, (x, y + lh + g, w, h - lh - g), g, out)
    return out

def rects(root, area, g):
    return {n.win: r for n, r in node_rects(root, area, g) if isinstance(n, Leaf)}

def _find_parent(n, win, parent=None):
    if n is None: return None, None
    if isinstance(n, Leaf): return (n, parent) if n.win == win else (None, None)
    return _find_parent(n.a, win, n) if win in leaves(n.a) else _find_parent(n.b, win, n)

def insert(root, new, target, area, g):
    """Add window `new` next to `target` (None = the last window). Returns the new root."""
    if root is None: return Leaf(new)
    ws = leaves(root)
    if target not in ws: target = ws[-1]
    r = rects(root, area, g)[target]
    leaf, parent = _find_parent(root, target)
    sp = Split("v" if r[2] >= r[3] else "h", leaf, Leaf(new))
    if parent is None: return sp
    if parent.a is leaf: parent.a = sp
    else: parent.b = sp
    return root

def remove(root, win):
    if root is None: return None
    if isinstance(root, Leaf): return None if root.win == win else root
    leaf, parent = _find_parent(root, win)
    if leaf is None: return root
    sib = parent.b if parent.a is leaf else parent.a
    if parent is root: return sib
    _, gp = _find_parent_node(root, parent)
    if gp.a is parent: gp.a = sib
    else: gp.b = sib
    return root

def _find_parent_node(n, target, parent=None):
    if n is target: return n, parent
    if isinstance(n, Split):
        for c in (n.a, n.b):
            r = _find_parent_node(c, target, n)
            if r[0] is not None: return r
    return None, None

def swap(root, a, b):
    la, _ = _find_parent(root, a); lb, _ = _find_parent(root, b)
    if la is not None and lb is not None: la.win, lb.win = lb.win, la.win

def move_divider(root, win, direction, delta=0.05):
    """Keyboard resize: move the nearest divider on that axis (L/R = vertical line, U/D = horizontal line) toward the direction."""
    axis = "v" if direction in ("L", "R") else "h"; sign = 1 if direction in ("R", "D") else -1
    leaf, parent = _find_parent(root, win)
    n = leaf
    while n is not None:
        _, par = _find_parent_node(root, n)
        if par is None: return False
        if par.d == axis:
            par.ratio = min(0.85, max(0.15, par.ratio + sign * delta)); return True
        n = par
    return False

def fit_ratio(root, win, area, g, new):
    """The user dragged a window edge: set the ratio of the nearest splits so the window has the new size. new = (x, y, w, h)."""
    changed = False; nr = dict((id(n), r) for n, r in node_rects(root, area, g))
    leaf, _ = _find_parent(root, win); n = leaf; done = set()
    while n is not None:
        _, par = _find_parent_node(root, n)
        if par is None: break
        x, y, w, h = nr[id(par)]
        if par.d not in done:
            full = (w if par.d == "v" else h) - g; size = new[2] if par.d == "v" else new[3]
            cur = nr[id(n)][2] if par.d == "v" else nr[id(n)][3]
            if full > 0 and abs(size - cur) > 6:
                ratio = size / full if par.a is n else 1 - size / full
                par.ratio = min(0.85, max(0.15, ratio)); changed = True; done.add(par.d)
        n = par
    return changed

def window_at(rs, x, y, skip=None):
    for w, (rx, ry, rw, rh) in rs.items():
        if w != skip and rx <= x < rx + rw and ry <= y < ry + rh: return w
    return None
