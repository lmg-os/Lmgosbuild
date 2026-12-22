#!/usr/bin/python3
"""Repair what an in-place upgrade can leave behind: the new version's system groups and users (the account files
are kept from the old system) and the special permissions/owners of system files. Runs as root; safe to repeat."""
import grp, hashlib, json, os, pwd, subprocess, sys

MANIFEST = "usr/lib/lmg/system.manifest.json"
STAMP = "var/lib/lmg/sysrepair.stamp"
SKIP_TOP = ("proc", "sys", "dev", "run", "tmp", "home", "root", "var", "mnt", "media", "srv", "boot")


def collect(root="/"):
    """What the freshly built image looks like: system accounts, and every file that is not plain root:root."""
    def rows(name):
        with open(os.path.join(root, "etc", name), encoding="utf-8") as f:
            return [l.rstrip("\n").split(":") for l in f if l.strip() and not l.startswith("#")]
    groups = {int(r[2]): r for r in rows("group")}
    users = {int(r[2]): r for r in rows("passwd")}
    man = {"groups": [{"name": r[0], "members": [m for m in r[3].split(",") if m]} for i, r in sorted(groups.items()) if 0 < i < 1000],
           "users": [{"name": r[0], "group": groups.get(int(r[3]), [""])[0], "home": r[5], "shell": r[6]} for i, r in sorted(users.items()) if 0 < i < 1000],
           "files": []}
    for top in sorted(os.listdir(root)):
        base = os.path.join(root, top)
        if top in SKIP_TOP or os.path.islink(base) or not os.path.isdir(base):
            continue
        for dp, dn, fn in os.walk(base):
            for name in dn + fn:
                p = os.path.join(dp, name)
                st = os.lstat(p)
                if os.path.islink(p) or not (st.st_uid or st.st_gid or st.st_mode & 0o6000):
                    continue
                u, g = users.get(st.st_uid), groups.get(st.st_gid)
                if u and g:
                    man["files"].append(["/" + os.path.relpath(p, root), st.st_mode & 0o7777, u[0], g[0]])
    return man


def _add_accounts(man, run):
    added = []
    for g in man.get("groups", []):
        try: grp.getgrnam(g["name"])
        except KeyError:
            run(["groupadd", "--system", g["name"]]); added.append(g["name"])
    new_users = []
    for u in man.get("users", []):
        try: pwd.getpwnam(u["name"])
        except KeyError:
            run(["useradd", "--system", "--no-create-home", "-g", u["group"], "-d", u["home"], "-s", u["shell"], u["name"]])
            new_users.append(u["name"]); added.append(u["name"])
    for g in man.get("groups", []):
        for m in g["members"]:
            if m in new_users:
                run(["gpasswd", "-a", m, g["name"]])
    return added


def _fix_files(man, root):
    fixed = 0
    for path, mode, user, group in man.get("files", []):
        p = os.path.join(root, path.lstrip("/"))
        try:
            st = os.lstat(p)
            if os.path.islink(p):
                continue
            uid, gid = pwd.getpwnam(user).pw_uid, grp.getgrnam(group).gr_gid
            if (st.st_uid, st.st_gid, st.st_mode & 0o7777) == (uid, gid, mode):
                continue
            os.chown(p, uid, gid)
            os.chmod(p, mode)         # after chown: chown clears setuid/setgid
            fixed += 1
        except (OSError, KeyError):
            pass
    return fixed


def _run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=600,
                              env=dict(os.environ, DEBIAN_FRONTEND="noninteractive")).returncode
    except Exception:
        return 1


def repair(root="/", run=_run, force=False):
    try:
        raw = open(os.path.join(root, MANIFEST), "rb").read()
        man = json.loads(raw)
    except (OSError, ValueError):
        return None
    digest = hashlib.sha256(raw).hexdigest()
    stamp = os.path.join(root, STAMP)
    try:
        if not force and open(stamp).read() == digest:
            return None
    except OSError:
        pass
    added = _add_accounts(man, run)
    fixed = _fix_files(man, root)
    run(["dpkg", "--configure", "-a", "--force-confold"])
    os.makedirs(os.path.dirname(stamp), exist_ok=True)
    with open(stamp, "w") as f:
        f.write(digest)
    return {"added": added, "fixed": fixed}


if __name__ == "__main__":
    if "--collect" in sys.argv:
        with open("/" + MANIFEST, "w") as f:
            json.dump(collect("/"), f, separators=(",", ":"))
    else:
        print(repair("/", force="--force" in sys.argv))
