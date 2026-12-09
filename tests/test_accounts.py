import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot_after_packages/usr/lib/lmg"))
import accounts_lib as A

def U(name, uid, full=""): return {"name": name, "uid": uid, "home": "/home/" + name, "shell": "/bin/bash", "full": full}

class T(unittest.TestCase):
    users = [U("nikan", 1000), U("sara", 1001), U("kid", 1002)]
    def test_names(self):
        for ok in ("sara", "a", "user_1", "x-y"): self.assertTrue(A.valid_username(ok), ok)
        for bad in ("", "Root", "root", "1abc", "a b", "a;b", "../x", "a" * 40, "-x", "admin", "x\n", None, 5): self.assertFalse(A.valid_username(bad), repr(bad))
    def test_passwords(self):
        self.assertTrue(A.valid_password("abcd")); self.assertFalse(A.valid_password("abc")); self.assertFalse(A.valid_password("a\nroot:x")); self.assertFalse(A.valid_password("x" * 200))
    def test_create(self):
        cmds, stdin = A.plan_create("newuser", "New User", True, "pass1234", self.users, {"audio", "sudo", "video"})
        self.assertEqual(cmds[0], ["useradd", "-m", "-s", "/bin/bash", "-c", "New User", "-G", "audio,video,sudo", "newuser"]); self.assertEqual(cmds[1], ["chpasswd"]); self.assertEqual(stdin, "newuser:pass1234\n")
        cmds, _ = A.plan_create("std", "", False, "pass1234", self.users, {"audio", "sudo"}); self.assertNotIn("sudo", cmds[0][cmds[0].index("-G") + 1])
        for args in (("sara", "x", False, "pass1234"), ("root", "x", False, "pass1234"), ("ok", "a:b", False, "pass1234"), ("ok", "x", False, "no")):
            with self.assertRaises(A.AccountError): A.plan_create(*args, self.users, {"audio"})
    def test_last_admin_is_protected(self):
        with self.assertRaises(A.AccountError): A.plan_delete("nikan", False, "sara", self.users, ["nikan"])
        with self.assertRaises(A.AccountError): A.plan_admin("nikan", False, "nikan", self.users, ["nikan"])
        with self.assertRaises(A.AccountError): A.plan_lock("nikan", True, "sara", self.users, ["nikan"])
        A.plan_admin("nikan", False, "nikan", self.users, ["nikan", "sara"])
    def test_cannot_delete_self_or_system(self):
        with self.assertRaises(A.AccountError): A.plan_delete("sara", False, "sara", self.users, ["nikan", "sara"])
        with self.assertRaises(A.AccountError): A.plan_delete("root", False, "nikan", self.users, ["nikan"])
        cmds, _ = A.plan_delete("kid", False, "nikan", self.users, ["nikan"]); self.assertEqual(cmds[-1], ["userdel", "-r", "kid"])
        cmds, _ = A.plan_delete("kid", True, "nikan", self.users, ["nikan"]); self.assertEqual(cmds[-1], ["userdel", "kid"])
    def test_restrict(self):
        with self.assertRaises(A.AccountError): A.restricted_text("", "nikan", True, self.users, ["nikan"])
        self.assertIn("kid\n", A.restricted_text("", "kid", True, self.users, ["nikan"])); self.assertNotIn("kid", A.restricted_text("kid\n", "kid", False, self.users, ["nikan"]).split("\n", 1)[1])
        self.assertTrue(A.is_restricted("kid", {"kid"}, ["nikan"])); self.assertFalse(A.is_restricted("nikan", {"nikan"}, ["nikan"]))   # an administrator is never locked out
    def test_real_users_and_shadow(self):
        class E:  # pwd-like entries
            def __init__(s, n, u, sh="/bin/bash"): s.pw_name, s.pw_uid, s.pw_dir, s.pw_shell, s.pw_gecos = n, u, "/home/" + n, sh, n.title() + ",,,"
        us = A.real_users([E("root", 0), E("daemon", 1, "/usr/sbin/nologin"), E("nikan", 1000), E("nobody", 65534), E("svc", 1001, "/usr/sbin/nologin"), E("sara", 1002)])
        self.assertEqual([u["name"] for u in us], ["nikan", "sara"])
        self.assertEqual(A.locked_users("nikan:$6$x:1::\nsara:!$6$y:1::\nkid:*:1::\n"), {"sara", "kid"})

if __name__ == "__main__": unittest.main()
