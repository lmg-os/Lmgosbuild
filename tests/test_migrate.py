#!/usr/bin/python3
"""The migration runner: runs each migration once, keeps the user's own values, makes a backup first."""
import json, os, sys, tempfile, unittest, stat
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg")

class T(unittest.TestCase):
    def test_run(self):
        T = tempfile.mkdtemp(); conf = T + "/conf"; os.makedirs(conf + "/lmg"); os.makedirs(conf + "/xfce4")
        json.dump({"language": "fa", "sidebar_enabled": False}, open(conf + "/lmg/settings.json", "w"))
        open(conf + "/xfce4/panel.xml", "w").write("MY PANEL")
        fake = T + "/bin"; os.makedirs(fake); x = fake + "/xfconf-query"          # a fake xfconf: remembers what was set
        open(x, "w").write('#!/bin/sh\nDB=%s/xdb\ntouch $DB\nc=$2; p=$4\nif [ "$5" = "-n" ]; then echo "$c $p" >> $DB; exit 0; fi\ngrep -q "^$c $p$" $DB; exit $?\n' % T)
        os.chmod(x, 0o755)
        env = dict(os.environ, LMG_USER_CONF=conf, PATH=fake + ":" + os.environ["PATH"], LMG_MIGRATIONS=os.path.join(LIB, "migrations"))
        import subprocess
        for _ in range(2):
            self.assertEqual(subprocess.run([sys.executable, os.path.join(LIB, "migrate.py")], env=env).returncode, 0)
        s = json.load(open(conf + "/lmg/settings.json"))
        self.assertEqual(s["language"], "fa"); self.assertEqual(s["sidebar_enabled"], False)       # the user's own value is kept
        self.assertEqual(open(conf + "/xfce4/panel.xml").read(), "MY PANEL")
        self.assertIn("0001-v1.1.py", json.load(open(conf + "/lmg/migrated.json")))
        self.assertEqual(len([d for d in os.listdir(conf + "/lmg") if d.startswith("backup-")]), 1)   # second run did nothing
        self.assertEqual(open(T + "/xdb").read().count("xfce4-screensaver /lock/enabled"), 1)

if __name__ == "__main__":
    unittest.main()
