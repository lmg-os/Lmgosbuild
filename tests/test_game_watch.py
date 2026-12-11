import sys,os; L=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","config","includes.chroot_after_packages","usr","lib","lmg"); sys.path.insert(0,L)
import game_watch as W, game_library as G
exe=G.make_game("exe","Foo","/home/u/Games/Foo/foo.exe"); nat=G.make_game("native","Bar","/opt/bar/bar"); st=G.make_game("steam","CS","steam://rungameid/730",appid=730)
cmds={10:["wine","C:\\Games\\Foo\\foo.exe"],11:["/opt/bar/bar","-x"],12:["lmg-wine-run","/home/u/Games/Foo/foo.exe"],13:["bash"],14:["/usr/bin/python3","/usr/lib/lmg/game_launcher.py","x"]}
r=W.match([exe,nat,st],cmds,steam_lookup=lambda a: 99 if a==730 else None); print(r)
assert r=={exe["id"]:10,nat["id"]:11,st["id"]:99}, r
r=W.match([exe,nat],{12:cmds[12],13:cmds[13]}); assert r=={}, r
print("OK")
