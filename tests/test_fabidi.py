#!/usr/bin/python3
"""lmg-fa-bidi: RLM goes in front of Persian strings that start with a Latin letter; nothing else changes; GTK gets default:RTL."""
import importlib.machinery, importlib.util, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HERE, "..", "config/includes.chroot_after_packages/usr/lib/lmg/bin/lmg-fa-bidi")
spec = importlib.util.spec_from_loader("fabidi", importlib.machinery.SourceFileLoader("fabidi", P)); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
RLM = "‏"
po = '''msgid ""
msgstr ""
"Content-Type: text/plain; charset=UTF-8\\n"

msgid "Open Settings"
msgstr "LMG Settings را باز کنید"

msgid "Plain"
msgstr "سلام دنیا"

msgid "English only"
msgstr "Thunar"

msgid "Markup"
msgstr "<b>LMG</b> را ببینید"

msgid "Long"
msgstr ""
"Thunar برای فایل‌ها "
"استفاده می‌شود"

msgid "default:LTR"
msgstr "default:LTR"
'''
new, ch = M.fix_po(po, "gtk30")
assert ch
assert 'msgstr "' + RLM + 'LMG Settings را باز کنید"' in new
assert 'msgstr "سلام دنیا"' in new                      # already right-to-left: untouched
assert 'msgstr "Thunar"' in new                          # no Persian letters: untouched
assert 'msgstr "' + RLM + '<b>LMG</b>' in new
assert '"' + RLM + 'Thunar برای' in new                  # multi-line string: mark goes in front of the text
assert 'msgstr "default:RTL"' in new and "X-LMG-Bidi: 1" in new
again, ch2 = M.fix_po(new, "other"); assert RLM + RLM not in again   # never doubled
assert M.first_strong_latin("%s LMG را") is True and M.first_strong_latin("۱۲ سلام LMG") is False
if shutil.which("msgfmt") and shutil.which("msgunfmt"):    # full round trip with the real tools
    d = tempfile.mkdtemp(); lm = d + "/usr/share/locale/fa/LC_MESSAGES"; os.makedirs(lm)
    open(d + "/a.po", "w", encoding="utf-8").write(po); subprocess.run(["msgfmt", "-o", lm + "/gtk30.mo", d + "/a.po"], check=True)
    assert M.process(lm + "/gtk30.mo") is True and M.process(lm + "/gtk30.mo") is False   # second run: skipped
    out = subprocess.run(["msgunfmt", lm + "/gtk30.mo"], capture_output=True, text=True).stdout
    assert RLM + "LMG Settings" in out and "default:RTL" in out
    print("fabidi ok (with msgfmt)")
else:
    print("fabidi ok (logic only)")
