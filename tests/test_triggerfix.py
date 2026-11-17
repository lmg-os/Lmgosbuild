import importlib.machinery, importlib.util, os, unittest
p = os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg/bin/lmg-dpkg-triggerfix")
ld = importlib.machinery.SourceFileLoader("tf", p); spec = importlib.util.spec_from_loader("tf", ld); tf = importlib.util.module_from_spec(spec); ld.exec_module(tf)
A = {"libwine": ["amd64", "i386"], "other": ["amd64"]}.get


class T(unittest.TestCase):
    def test_user_case(self):
        L = ["/usr/i686-w64-mingw32/lib libwine:amd64/noawait", "/usr/x/lib foo/await", "/usr/i686-w64-mingw32/lib libwine/noawait", "/usr/x86_64-w64-mingw32/lib libwine:amd64/noawait", "/usr/x86_64-w64-mingw32/lib libwine/noawait"]
        out, n = tf.fix_lines(L, lambda x: A(x, []))
        self.assertEqual(n, 2); self.assertEqual(out, [L[0], L[1], L[3]])
    def test_ambiguous_bare_gets_each_arch(self):
        out, n = tf.fix_lines(["/d libwine/noawait"], lambda x: A(x, []))
        self.assertEqual(out, ["/d libwine:amd64/noawait", "/d libwine:i386/noawait"])
    def test_clean_untouched(self):
        L = ["/d other/await", "/e libwine:i386/noawait", "/e libwine:amd64/noawait"]
        self.assertEqual(tf.fix_lines(L, lambda x: A(x, [])), (L, 0))
    def test_exact_duplicate(self):
        out, n = tf.fix_lines(["/d a:amd64/noawait", "/d a:amd64/noawait"], lambda x: [])
        self.assertEqual((len(out), n), (1, 1))


if __name__ == "__main__": unittest.main()
