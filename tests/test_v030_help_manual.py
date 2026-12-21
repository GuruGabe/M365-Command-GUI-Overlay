# tests/test_v030_help_manual.py - v0.30 (12-21-2026): Help > Manual and Help > Manual as PDF,
# and the browser version's Manual link. Opens no window: the menu is checked
# in the source, the opener with a stand-in browser and message box.
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import M365GUI as g

fails = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


WIKI = "https://github.com/GuruGabe/M365-Command-GUI-Overlay/wiki"
check(g.MANUAL_URL == WIKI, "Manual opens the wiki: " + g.MANUAL_URL)
check(g.MANUAL_PDF_URL == WIKI + "/M365GUI-Manual.pdf", "Manual as PDF: " + g.MANUAL_PDF_URL)

# The Help menu: Manual and Manual as PDF are its first two items.
source = open(os.path.join(ROOT, "M365GUI.py"), encoding="utf-8").read()
help_labels = []
for node in ast.walk(ast.parse(source)):
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr in ("add_command", "add_checkbutton")
            and isinstance(node.func.value, ast.Name) and node.func.value.id in ("help_menu", "helpm")):
        label = [k.value for k in node.keywords if k.arg == "label"]
        help_labels.append((node.lineno, ast.unparse(label[0]) if label else ""))
help_labels.sort()
check([l for _n, l in help_labels[:2]] == ["'Manual'", "'Manual as PDF'"],
      "Help menu starts with Manual, Manual as PDF (%r)" % [l for _n, l in help_labels[:3]])


# The opener, with a stand-in for the browser and the message box.
class Fake:
    pass


opened, shown = [], []
g.webbrowser.open = lambda url: opened.append(url) or True
g.messagebox.showinfo = lambda *a, **k: shown.append(a)
me = Fake()
getattr(g, "M365Gui")._open_manual(me)
getattr(g, "M365Gui")._open_manual(me, pdf=True)
check(opened == [WIKI, WIKI + "/M365GUI-Manual.pdf"] and not shown, "opens both in the browser")
opened.clear()
g.webbrowser.open = lambda url: False                       # no browser could start


def broken(url):
    raise OSError("no browser")


getattr(g, "M365Gui")._open_manual(me)
g.webbrowser.open = broken
getattr(g, "M365Gui")._open_manual(me, pdf=True)
check(len(shown) == 2 and WIKI in shown[0][1] and "Manual.pdf" in shown[1][1],
      "without a browser the address is shown instead")

# The browser version's page links to the manual, in a new tab.
import m365_web as w                                         # noqa: E402
page = w.PAGE
check(('href="' + WIKI + '" target="_blank" rel="noopener noreferrer">Manual</a>') in page,
      "browser version: Manual link at the top")

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
