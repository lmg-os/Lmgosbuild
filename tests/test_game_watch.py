import sys,os; L=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","config","includes.chroot_after_packages","usr","lib","lmg"); sys.path.insert(0,L)
import game_watch as W, game_library as G
exe=G.make_game("exe","Foo","/home/u/Games/Foo/foo.exe"); nat=G.make_game("native","Bar","/opt/bar/bar"); st=G.make_game("steam","CS","steam://rungameid/730",appid=730)
cmds={10:["wine","C:\\Games\\Foo\\foo.exe"],11:["/opt/bar/bar","-x"],12:["lmg-wine-run","/home/u/Games/Foo/foo.exe"],13:["bash"],14:["/usr/bin/python3","/usr/lib/lmg/game_launcher.py","x"]}
r=W.match([exe,nat,st],cmds,steam_lookup=lambda a: 99 if a==730 else None); print(r)
assert r=={exe["id"]:10,nat["id"]:11,st["id"]:99}, r
r=W.match([exe,nat],{12:cmds[12],13:cmds[13]}); assert r=={}, r

# ---- started from a file manager: relative paths, scripts, symlinks
import tempfile
d = tempfile.mkdtemp(); os.makedirs(d + "/g"); open(d + "/g/bar", "w").write("x"); open(d + "/g/start.sh", "w").write("x"); os.symlink(d + "/g/bar", d + "/link")
n1 = G.make_game("native", "Bar", d + "/g/bar"); n2 = G.make_game("native", "Start", d + "/g/start.sh"); n3 = G.make_game("native", "Link", d + "/link")
r = W.match([n1, n2], {20: ["./bar"], 21: ["/bin/sh", "./start.sh"]}, cwds={20: d + "/g", 21: d + "/g"}); assert r == {n1["id"]: 20, n2["id"]: 21}, r
assert W.match([n1], {22: ["./bar"]}, cwds={22: "/somewhere/else"}) == {}
assert W.match([n3], {23: ["bar"]}, cwds={23: d}, exes={23: d + "/g/bar"}) == {n3["id"]: 23}          # started through the symlink / by its real executable
# ---- games added from a .desktop launcher
ad = tempfile.mkdtemp()
open(ad + "/stk.desktop", "w").write("[Desktop Entry]\nName=STK\nExec=env MESA_X=1 /usr/games/supertuxkart %U\n")
open(ad + "/cs.desktop", "w").write("[Desktop Entry]\nName=CS\nExec=steam steam://rungameid/730\n")
open(ad + "/fp.desktop", "w").write("[Desktop Entry]\nName=FP\nExec=flatpak run --branch=stable org.x.Game @@u %U @@\n")
assert W.desktop_info("stk", [ad]) == {"cmd": "supertuxkart", "steam": None, "flatpak": None}, W.desktop_info("stk", [ad])
assert W.desktop_info("cs", [ad])["steam"] == 730 and W.desktop_info("fp", [ad])["flatpak"] == "org.x.Game" and W.desktop_info("nope", [ad]) == {}
dk = lambda stem: W.desktop_info(stem, [ad])
g1 = G.make_game("desktop", "STK", "stk"); g2 = G.make_game("desktop", "CS", "cs"); g3 = G.make_game("desktop", "FP", "fp")
r = W.match([g1, g2, g3], {30: ["/usr/games/supertuxkart", "--fullscreen"], 31: ["bwrap", "--args", "x"], 32: ["bash"]}, steam_lookup=lambda a: 77 if a == 730 else None, desk=dk)
assert r == {g1["id"]: 30, g2["id"]: 77, g3["id"]: 31}, r
assert W.match([g1], {33: ["/usr/bin/python3", "/usr/lib/lmg/game_watch.py"], 34: ["lmg-game-launch", "stk"]}, desk=dk) == {}
# ---- the overlay file
import lmg_hud as H
f = tempfile.mkdtemp() + "/live.conf"
assert H.write_live(True, {"gaming_fps": True, "gaming_hud_temp": True, "gaming_hud_usage": True, "gaming_hud_ram": False}, f) and "fps" in open(f).read() and "cpu_temp" in open(f).read()
assert not H.write_live(True, {"gaming_fps": True, "gaming_hud_temp": True, "gaming_hud_usage": True, "gaming_hud_ram": False}, f)      # unchanged: not rewritten
ino = os.stat(f).st_ino; H.write_live(False, path=f); assert open(f).read() == "no_display\n" and os.stat(f).st_ino == ino          # in place: MangoHud keeps watching it
assert H.wanted(True, {"gaming_fps": False}) and not H.wanted(False, {"gaming_fps": True}) and H.wanted(None, {"gaming_fps": True}) and not H.wanted(None, {"gaming_fps": False})
print("OK")
