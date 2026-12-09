import sys, os, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import game_library as G
class T(unittest.TestCase):
    def test_steam(self):
        with tempfile.TemporaryDirectory() as h:
            sa = h + "/.steam/steam/steamapps"; os.makedirs(sa); ex = h + "/ext/steamapps"; os.makedirs(ex)
            open(sa + "/libraryfolders.vdf", "w").write('"libraryfolders"\n{\n "0" { "path" "%s" }\n}\n' % (h + "/ext"))
            open(sa + "/appmanifest_730.acf", "w").write('"AppState"\n{\n"appid"\t"730"\n"name"\t"Counter-Strike 2"\n}')
            open(ex + "/appmanifest_1.acf", "w").write('"AppState"\n{\n"appid"\t"1"\n"name"\t"Proton 9.0"\n}')
            open(ex + "/appmanifest_570.acf", "w").write('"AppState"\n{\n"appid"\t"570"\n"name"\t"Dota 2"\n}')
            g = G.detect_steam(h); self.assertEqual(sorted(x["name"] for x in g), ["Counter-Strike 2", "Dota 2"]); self.assertEqual(g[0]["kind"], "steam")
    def test_exes_and_sync(self):
        with tempfile.TemporaryDirectory() as h:
            os.makedirs(h + "/Games/Foo"); open(h + "/Games/Foo/foo.exe", "w").close(); open(h + "/Games/Foo/unins000.exe", "w").close(); open(h + "/Games/solo_game.exe", "w").close()
            f = G.detect_exes([h + "/Games"]); self.assertEqual(sorted(x["name"] for x in f), ["Foo", "Solo Game"])
            d = {"games": []}; self.assertEqual(G.sync(d, f), 2); self.assertEqual(G.sync(d, f), 0)
            self.assertTrue(G.remove(d, d["games"][0]["id"])); self.assertEqual(G.sync(d, f), 0)   # removed auto games stay removed
    def test_desktop(self):
        with tempfile.TemporaryDirectory() as h:
            open(h + "/a.desktop", "w").write("[Desktop Entry]\nType=Application\nName=Chess\nCategories=Game;BoardGame;\nExec=x\n")
            open(h + "/b.desktop", "w").write("[Desktop Entry]\nType=Application\nName=Editor\nCategories=Utility;\nExec=y\n")
            g = G.detect_desktop([h]); self.assertEqual([x["name"] for x in g], ["Chess"]); self.assertEqual(g[0]["target"], "a")
    def test_launch(self):
        ex = G.make_game("exe", "Foo", "/g/foo.exe"); g = G.make_game("native", "N", "/bin/n"); g["profile"] = {"fps": True, "args": "-w 1", "env": "A=1 bad;x B=2"}
        a, e = G.launch_command(ex, have=set()); self.assertEqual(a, ["lmg-wine-run", "/g/foo.exe"]); self.assertEqual(e["LMG_BOOST_DONE"], "1"); self.assertNotIn("LMG_FPS", e)
        a, e = G.launch_command(g, have={"gamemoderun", "mangohud"}); self.assertEqual(a, ["gamemoderun", "mangohud", "/bin/n", "-w", "1"]); self.assertEqual((e["A"], e["B"]), ("1", "2")); self.assertNotIn("bad;x", e)
        st = G.make_game("steam", "S", "steam://rungameid/5", "5"); self.assertEqual(G.launch_command(st, have={"steam"})[0], ["steam", "steam://rungameid/5"])
    def test_steam_pid(self):
        with tempfile.TemporaryDirectory() as p:
            os.makedirs(p + "/42"); open(p + "/42/environ", "wb").write(b"A=1\0SteamAppId=730\0"); open(p + "/42/cmdline", "wb").write(b"game\0")
            os.makedirs(p + "/43"); open(p + "/43/environ", "wb").write(b"SteamAppId=5\0"); open(p + "/43/cmdline", "wb").write(b"x\0")
            self.assertEqual(G.steam_pid(730, p), 42); self.assertIsNone(G.steam_pid(99, p))
    def test_catalog_and_store(self):
        c = G.catalog(["Counter-Strike 2"]); self.assertGreater(len(c), 60); self.assertTrue(next(x for x in c if x["appid"] == 730)["installed"])
        with tempfile.TemporaryDirectory() as h:
            d = {"games": [G.make_game("exe", "A", "/a.exe")]}; self.assertTrue(G.save(d, h + "/x/g.json")); self.assertEqual(G.load(h + "/x/g.json")["games"][0]["name"], "A"); self.assertEqual(G.load(h + "/none")["games"], [])
if __name__ == "__main__": unittest.main()
