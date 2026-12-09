#!/usr/bin/python3
"""Builds the Accounts page on a virtual screen and checks the list shows people accounts, detail buttons and rules (no root needed)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg")); sys.path.insert(0, os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg/modules"))
from lmgcommon import *
import accounts_lib as A
init_i18n({"language": "en"}); load_css()
class E:
    def __init__(s, n, u): s.pw_name, s.pw_uid, s.pw_dir, s.pw_shell, s.pw_gecos = n, u, "/home/" + n, "/bin/bash", n.title() + ",,,"
A.real_users = lambda passwd=None, _o=A.real_users: _o([E("nikan", 1000), E("sara", 1001)])
A.admins = lambda users=None, group_mem=None: ["nikan"]
import accounts
accounts.getpass.getuser = lambda: "nikan"
p = accounts.Page(None); p.show_all()
assert len(p.list.get_children()) == 2
p.list.select_row(p.list.get_children()[1]); assert p.sel == "sara"
labels = []
def walk(w):
    if isinstance(w, Gtk.Button): labels.append(w.get_label())
    if isinstance(w, Gtk.Container): [walk(c) for c in w.get_children()]
walk(p.det); print(labels)
assert any("Delete" in l for l in labels) and any("administrator" in l for l in labels)
p.list.select_row(p.list.get_children()[0]); labels.clear(); walk(p.det)
assert not any("Delete" in l for l in labels), "you cannot delete yourself"
print("accounts ui ok")
