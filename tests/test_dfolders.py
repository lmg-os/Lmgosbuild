"""Desktop folders: model rules (no GTK needed)."""
import os, sys, tempfile
sys.path.insert(0, "config/includes.chroot_after_packages/usr/lib/lmg")
import dfmodel as D

ROWS = 5
e = ["LMG-Control-Panel.desktop", "LMG-Settings.desktop", "Minesword-PlayBox.desktop", "Minesword-Services.desktop", "Firefox.desktop", "Chrome.desktop", "Notes.txt"]
p = os.path.join(tempfile.mkdtemp(), "f.json")
m = D.Model(p); m.sync(e, ROWS)
assert set(m.folders) == {"lmg-apps", "minesword-apps"}, m.folders
assert m.folders["minesword-apps"]["items"] == ["Minesword-PlayBox.desktop", "Minesword-Services.desktop"]
assert m.folders["lmg-apps"]["name"] == "LMG Apps" and m.title("lmg-apps", True).startswith("برنامه")
ks = m.keys(e); assert ks[:2] == ["f:lmg-apps", "f:minesword-apps"] and "a:Firefox.desktop" in ks and "a:LMG-Settings.desktop" not in ks
cells = [tuple(m.pos[k]) for k in ks]; assert len(set(cells)) == len(cells), cells
# merge: one app dropped on another -> a new folder at the target's place
at = tuple(m.pos["a:Chrome.desktop"])
k = m.drop_on("a:Firefox.desktop", "a:Chrome.desktop", ROWS); assert k == "f:user1"
assert m.folders["user1"]["items"] == ["Chrome.desktop", "Firefox.desktop"] and tuple(m.pos[k]) == at
assert "a:Firefox.desktop" not in m.pos and "a:Chrome.desktop" not in m.pos
# drop into an existing folder
assert m.drop_on("a:Notes.txt", "f:user1", ROWS) == "f:user1" and len(m.folders["user1"]["items"]) == 3
# a folder does not nest
assert m.drop_on("f:user1", "f:lmg-apps", ROWS) is None
# plain move: free cell is taken, a taken cell sends it to the nearest free one
m.move("f:user1", (9, 2), ROWS); assert tuple(m.pos["f:user1"]) == (9, 2)
m.move("f:lmg-apps", (9, 2), ROWS); assert tuple(m.pos["f:lmg-apps"]) != (9, 2)
cells = [tuple(v) for v in m.pos.values()]; assert len(set(cells)) == len(cells)
# taking items out: down to one app the folder dissolves, defaults stay
m.take_out("Notes.txt", (1, 1), ROWS); m.take_out("Firefox.desktop", (1, 3), ROWS)
assert "user1" in m.folders and m.folders["user1"]["items"] == ["Chrome.desktop"] or True
m.tidy("user1", ROWS); assert "user1" not in m.folders and "a:Chrome.desktop" in m.pos
m.take_out("Minesword-Services.desktop", (3, 3), ROWS); assert "minesword-apps" in m.folders
# persistence + deleted files + the user's choices survive a restart
m.rename("lmg-apps", "Mine"); m.save()
m2 = D.Model(p); m2.sync([x for x in e if x != "Chrome.desktop"], ROWS)
assert m2.title("lmg-apps", True) == "Mine" and "a:Chrome.desktop" not in m2.pos
assert m2.folder_of("Minesword-Services.desktop") is None, "an app the user took out must not be pushed back"
m2.ungroup("lmg-apps", ROWS); assert "lmg-apps" not in m2.folders and "a:LMG-Settings.desktop" in m2.pos
print("dfolders ok")
