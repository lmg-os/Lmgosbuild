"""Accounts (like Windows' User Accounts): what may be created / changed, and the exact system commands for it.
Everything here is plain functions (validation + command lists) so it can be tested without root; lmg-helper runs the commands.
Rules that protect the computer: system users are never touched, the last administrator can never be removed or demoted, the signed-in user cannot be deleted,
names and passwords are validated strictly, and every command is a list (no shell)."""
import os, pwd, re, grp

MIN_UID = 1000
RESTRICT_FILE = "/etc/lmg/control-panel-restricted"          # one user name per line: those users cannot open Control Panel / Settings
USER_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,30}$")
RESERVED = {"root", "daemon", "bin", "sys", "sync", "games", "man", "lp", "mail", "news", "uucp", "proxy", "www-data", "backup", "list", "irc", "nobody",
            "lightdm", "sudo", "admin", "administrator", "guest", "user", "system", "lmg", "live", "postmaster", "ftp", "ssh", "sshd", "messagebus"}
STANDARD_GROUPS = ["audio", "video", "plugdev", "netdev", "cdrom", "lpadmin", "bluetooth", "scanner", "dialout"]
ADMIN_GROUPS = ["sudo"]

class AccountError(Exception):
    """message is safe to show to the user."""

def valid_username(name):
    if not isinstance(name, str) or not USER_RE.fullmatch(name): return False
    return name not in RESERVED

def valid_fullname(s):
    return isinstance(s, str) and len(s) <= 60 and not re.search(r"[:,\n\r\x00-\x1f]", s)

def valid_password(p):
    return isinstance(p, str) and 4 <= len(p) <= 128 and not re.search(r"[\n\r\x00]", p)

def real_users(passwd=None):
    """[{name, uid, home, shell, full}] of the people accounts (uid >= 1000, not nobody)."""
    out = []
    for e in (passwd if passwd is not None else pwd.getpwall()):
        if MIN_UID <= e.pw_uid < 60000 and e.pw_name != "nobody" and not e.pw_shell.endswith(("nologin", "false")):
            out.append({"name": e.pw_name, "uid": e.pw_uid, "home": e.pw_dir, "shell": e.pw_shell, "full": e.pw_gecos.split(",")[0]})
    return sorted(out, key=lambda u: u["uid"])

def group_members(group, groups=None):
    try:
        g = grp.getgrnam(group) if groups is None else groups[group]
        return set(g.gr_mem)
    except (KeyError, AttributeError): return set()

def admins(users=None, group_mem=None):
    sudo = group_mem if group_mem is not None else group_members("sudo")
    return [u["name"] for u in (users if users is not None else real_users()) if u["name"] in sudo]

def locked_users(shadow_text):
    """names whose password field starts with '!' or '*' in /etc/shadow text."""
    out = set()
    for ln in (shadow_text or "").splitlines():
        p = ln.split(":")
        if len(p) > 1 and p[1][:1] in ("!", "*"): out.add(p[0])
    return out

def load_restricted(path=RESTRICT_FILE):
    try: return {l.strip() for l in open(path) if l.strip() and not l.startswith("#")}
    except OSError: return set()

def exists_groups(names, existing=None):
    ex = existing if existing is not None else {g.gr_name for g in grp.getgrall()}
    return [n for n in names if n in ex]

# ---------- plans: every function returns (list of commands, stdin text or None) ----------
def plan_create(name, full, admin, password, users, existing_groups=None):
    if not valid_username(name): raise AccountError("The user name must start with a letter and use only small letters, digits, - and _ (up to 31).")
    if any(u["name"] == name for u in users) or name in {e.pw_name for e in pwd.getpwall()}: raise AccountError("This user name is already used.")
    if not valid_fullname(full): raise AccountError("The full name is not valid.")
    if not valid_password(password): raise AccountError("The password must be 4 to 128 characters.")
    groups = exists_groups(STANDARD_GROUPS + (ADMIN_GROUPS if admin else []), existing_groups)
    cmd = ["useradd", "-m", "-s", "/bin/bash", "-c", full or name] + (["-G", ",".join(groups)] if groups else []) + [name]
    return [cmd, ["chpasswd"]], "%s:%s\n" % (name, password)

def plan_delete(name, keep_home, caller, users, admin_names):
    if not any(u["name"] == name for u in users): raise AccountError("This is not a normal user account.")
    if name == caller: raise AccountError("You cannot delete the account you are signed in with.")
    if name in admin_names and len(admin_names) <= 1: raise AccountError("This is the only administrator. Make another account an administrator first.")
    return [["pkill", "-KILL", "-u", name], ["userdel"] + ([] if keep_home else ["-r"]) + [name]], None

def plan_password(name, password, users):
    if not any(u["name"] == name for u in users): raise AccountError("This is not a normal user account.")
    if not valid_password(password): raise AccountError("The password must be 4 to 128 characters.")
    return [["chpasswd"]], "%s:%s\n" % (name, password)

def plan_admin(name, on, caller, users, admin_names):
    if not any(u["name"] == name for u in users): raise AccountError("This is not a normal user account.")
    if on: return [["usermod", "-aG", "sudo", name]], None
    if name in admin_names and len(admin_names) <= 1: raise AccountError("This is the only administrator. It cannot become a standard user.")
    return [["gpasswd", "-d", name, "sudo"]], None

def plan_fullname(name, full, users):
    if not any(u["name"] == name for u in users): raise AccountError("This is not a normal user account.")
    if not valid_fullname(full): raise AccountError("The full name is not valid.")
    return [["usermod", "-c", full, name]], None

def plan_lock(name, on, caller, users, admin_names):
    if not any(u["name"] == name for u in users): raise AccountError("This is not a normal user account.")
    if on and name == caller: raise AccountError("You cannot turn off the account you are signed in with.")
    if on and name in admin_names and len(admin_names) <= 1: raise AccountError("This is the only administrator.")
    return ([["usermod", "-L", name], ["pkill", "-KILL", "-u", name]] if on else [["usermod", "-U", name]]), None

def restricted_text(old_text, name, on, users, admin_names=None):
    """New content of the restriction file; administrators can never be restricted (they could undo it anyway)."""
    if not any(u["name"] == name for u in users): raise AccountError("This is not a normal user account.")
    cur = {l.strip() for l in (old_text or "").splitlines() if l.strip() and not l.startswith("#")}
    if on:
        if name in (admin_names if admin_names is not None else admins(users)): raise AccountError("Administrators cannot be restricted.")
        cur.add(name)
    else: cur.discard(name)
    return "# users who cannot open Control Panel / Settings (managed by Accounts)\n" + "".join(n + "\n" for n in sorted(cur))

def is_restricted(user, restricted=None, admin_names=None):
    r = restricted if restricted is not None else load_restricted()
    a = admin_names if admin_names is not None else admins()
    return user in r and user not in a
