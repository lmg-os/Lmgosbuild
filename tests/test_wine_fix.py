#!/usr/bin/python3
import sys, os, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "config", "includes.chroot_after_packages", "usr", "lib", "lmg"))
import wine_fix as W
log = """err:module:import_dll Library MSVCP140.dll (which is needed by L"C:\\\\game\\\\game.exe") not found
err:module:import_dll Library XINPUT1_3.dll (which is needed by L"C:\\\\game\\\\game.exe") not found
err:module:import_dll Library d3dx9_43.dll (which is needed by L"C:\\\\game\\\\game.exe") not found
err:module:LdrInitializeThunk Importing dlls for L"C:\\\\game\\\\game.exe" failed, status c0000135
"""
assert W.missing_dlls(log) == ["msvcp140.dll", "xinput1_3.dll", "d3dx9_43.dll"], W.missing_dlls(log)
assert W.needed_verbs(log) == ["vcrun2022", "xinput", "d3dx9"], W.needed_verbs(log)
assert W.verb_for("vcruntime140_1.dll") == "vcrun2022" and W.verb_for("msvcr100.dll") == "vcrun2010" and W.verb_for("d3dx11_43.dll") == "d3dx11_43" and W.verb_for("foo.dll") is None
assert W.needed_verbs("err:mscoree:CLRRuntimeInfo_GetRuntimeHost Failed to load mono") == ["dotnet48"]
assert [k for k, _ in W.hints("Bad EXE format for C:\\\\a.exe")] == ["wine32"] and W.hints("fine") == []
# installer: runs each verb once, remembers success, gives up after 3 failed tries, silent without internet
d = tempfile.mkdtemp(); calls = []; W.online = lambda timeout=3: True
ok = lambda cmd, timeout=None: calls.append(cmd[-1]) or 0
assert W.install_verbs(d, ["vcrun2022", "xinput"], ok, lambda m: None, which=lambda n: "/x") == ["vcrun2022", "xinput"]
assert W.install_verbs(d, ["vcrun2022"], ok, lambda m: None, which=lambda n: "/x") == [] and calls == ["vcrun2022", "xinput"]
bad = lambda cmd, timeout=None: 1
for _ in range(5): W.install_verbs(d, ["d3dx9"], bad, lambda m: None, which=lambda n: "/x")
assert W._state(d)["d3dx9.try"] == 3
W.online = lambda timeout=3: False
assert W.install_verbs(tempfile.mkdtemp(), ["xact"], ok, lambda m: None, which=lambda n: "/x") == []
reg = '[Software\\\\X]\n"a"="b"\n\n[Control Panel\\\\Colors]\n#time=1\n"Window"="255 255 255"\n"Scrollbar"="200 200 200"\n\n[Z]\n'
out = W.set_colors(reg, {"Window": "10 18 34"})
assert '"Window"="10 18 34"' in out and '"Window"="255 255 255"' not in out and '"Scrollbar"="200 200 200"' in out and "[Z]" in out and out.count("[Control Panel") == 1
assert '[Control Panel\\\\Colors]' in W.set_colors('[A]\n"x"="y"\n', {"Window": "1 2 3"})
print("wine fix ok")
