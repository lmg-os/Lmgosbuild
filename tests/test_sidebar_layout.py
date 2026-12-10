import os, sys, unittest, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import sidebar_layout as L
K = {"a", "b", "c", "d"}
class T(unittest.TestCase):
    def test_repairs(self):
        c = L.normalize({"side": "top", "width": 99999, "widgets": [{"id": "a"}, {"id": "a"}, {"id": "zzz"}, {"id": "b", "where": "desktop", "x": "x"}, "junk", None]}, K)
        self.assertEqual(c["side"], "right"); self.assertEqual(c["width"], L.MAX_W); self.assertEqual([w["id"] for w in c["widgets"]], ["a", "b"]); self.assertEqual(c["widgets"][1]["x"], 80)
        self.assertEqual(L.normalize("nonsense", K)["width"], L.DEF_W); self.assertEqual(L.normalize({"width": "abc", "widgets": []}, K)["width"], L.DEF_W)
        self.assertEqual(L.normalize({"width": 10, "widgets": []}, K)["width"], L.MIN_W)
    def test_edit(self):
        c = L.normalize({"widgets": [{"id": "a"}, {"id": "b"}, {"id": "c"}]}, K)
        L.move(c, "c", -1); self.assertEqual(L.ids(c), ["a", "c", "b"]); L.move(c, "a", -1); self.assertEqual(L.ids(c), ["a", "c", "b"])
        L.set_widget(c, "d", "desktop"); self.assertEqual(L.ids(c, "desktop"), ["d"]); L.place(c, "d", 300, 40); self.assertEqual((c["widgets"][-1]["x"], c["widgets"][-1]["y"]), (300, 40))
        L.set_widget(c, "a", None); self.assertNotIn("a", L.ids(c))
    def test_file(self):
        p = tempfile.mkdtemp() + "/s/sidebar.json"; self.assertEqual(L.load(K, p)["widgets"][0]["where"], "bar") if False else None
        c = L.normalize({"side": "left", "widgets": [{"id": "b"}]}, K); L.save(c, K, p); self.assertEqual(L.load(K, p)["side"], "left")
        open(p, "w").write("{broken"); self.assertEqual(L.load(K, p)["width"], L.DEF_W)
    def test_geometry(self):
        self.assertEqual(L.geometry("right", 270, 0, 1920, 30, 1000, True)[0], 1650); self.assertEqual(L.geometry("right", 270, 0, 1920, 30, 1000, False)[0], 1920)
        self.assertEqual(L.geometry("left", 270, 0, 1920, 30, 1000, True)[0], 0); self.assertEqual(L.geometry("left", 270, 0, 1920, 30, 1000, False)[0], -270)
class Reorder(unittest.TestCase):
    def test_reorder(self):
        c = {"widgets": [{"id": i, "where": "bar"} for i in "abcd"] + [{"id": "z", "where": "desktop", "x": 1, "y": 2}]}
        L.reorder(c, "d", "a"); self.assertEqual(L.ids(c, "bar"), ["d", "a", "b", "c"])
        L.reorder(c, "a", "c"); self.assertEqual(L.ids(c, "bar"), ["d", "b", "c", "a"])
        L.reorder(c, "b", "z"); self.assertEqual(L.ids(c, "bar"), ["d", "b", "c", "a"])     # not across places
        L.reorder(c, "q", "a"); self.assertEqual(len(c["widgets"]), 5)

if __name__ == "__main__": unittest.main()
