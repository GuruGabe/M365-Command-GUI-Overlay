# test_v029_folder_warning.py - 0.29: the startup warning when M365GUI, the
# m365 CLI or Node.js runs from a folder other people can change (Help menu
# check, "Remind me next time", "Don't warn me about these folders", the
# on/off switch, the How to fix text) and the browser version's banner data.
# The folder check itself is faked here (tests/test_v029_folder_safety.py
# tests it for real). The window stays hidden and the clipboard is a
# stand-in: nothing shows on screen.
import os, sys, json, tempfile, time, configparser
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import M365GUI as m
import folder_safety

fails = []
def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)

if os.name != "nt":
    print("SKIP: the folder warning is Windows-only")
    print("FAILURES: 0")
    sys.exit(0)

tmp = tempfile.mkdtemp(prefix="m365gui_fw_")
m.INI_PATH, m.LOG_DIR = os.path.join(tmp, "m365gui.ini"), os.path.join(tmp, "Logs")
m.TASKLISTS_PATH = os.path.join(tmp, "m365gui_tasklists.json")
CLI_DIR = os.path.join(tmp, "npm")
os.makedirs(CLI_DIR)
CLI = os.path.join(CLI_DIR, "m365.cmd")
open(CLI, "w").close()
m.find_m365 = lambda saved: CLI
m.find_node = lambda near="": sys.executable
m.M365Gui._check_updates_async = lambda *a, **k: None
m.M365Gui._maybe_show_whats_new = lambda *a, **k: None
m.M365Gui._check_silent_update_result = lambda *a, **k: None
m.M365Gui._refresh_account = lambda *a, **k: None
infos = []
m.messagebox.showinfo = lambda *a, **k: infos.append(a)

OPEN = {"label": "m365 CLI", "folder": CLI_DIR, "program": CLI, "groups": ["Authenticated Users"],
        "sids": ["S-1-5-11"], "where": CLI_DIR, "secure": CLI_DIR}
fake = {"found": [OPEN]}
calls = []
def fake_check(label, folder, program="", read=None):
    calls.append(label)
    for f in fake["found"]:
        if f["label"] == label:
            return dict(f)
    return None
folder_safety.check = fake_check

clip = []
def quiet(app):
    app.withdraw()
    app.clipboard_clear = lambda: clip.clear()
    app.clipboard_append = lambda text: clip.append(text)
    return app

def pump(app, seconds=0.6):
    end = time.time() + seconds
    while time.time() < end:
        app.update(); time.sleep(0.03)

def windows(app, word):
    return [w for w in app.winfo_children()
            if isinstance(w, m.tk.Toplevel) and word in w.title()]

def buttons(widget):
    out = []
    for child in widget.winfo_children():
        if isinstance(child, m.ttk.Button):
            out.append(child)
        out += buttons(child)
    return out

def press(win, text):
    for b in buttons(win):
        if b.cget("text") == text:
            b.invoke(); return True
    return False

def ini():
    cp = configparser.ConfigParser(); cp.read(m.INI_PATH); return cp

app = quiet(m.M365Gui())
pump(app, 3.6)                       # startup checks after 1.5 s, the folder check 1 s later
check(set(calls) >= {"M365GUI", "m365 CLI", "Node.js"}, "startup: M365GUI, the CLI and Node.js checked (%s)" % calls)
w = windows(app, "folder other people")
check(len(w) == 1, "startup: the CLI's folder can be changed -> one warning window")
labels = [b.cget("text") for b in buttons(w[0])] if w else []
check(labels[:1] == ["How to fix..."] and "Remind me next time" in labels
      and "Don't warn me about these folders" in labels, "startup buttons: %s" % labels)
if w:
    press(w[0], "How to fix..."); pump(app)
    fx = windows(app, "How to fix")
    txt = app._folder_fix_text([OPEN])
    check(len(fx) == 1 and "%APPDATA%\\npm" in txt and "icacls" in txt, "How to fix: the npm advice and the commands")
    press(fx[0], "Copy the commands")
    check(clip == [folder_safety.all_commands([OPEN])] and infos, "Copy the commands -> clipboard")
    fx[0].destroy()
    press(w[0], "Remind me next time"); pump(app)
check(not windows(app, "folder other people") and not ini().has_option("m365gui", "folder_warning_ignore"),
      "Remind me next time: closes, remembers nothing")
app._check_folders_async(auto=True); pump(app, 1.0)
w = windows(app, "folder other people")
check(len(w) == 1 and press(w[0], "Don't warn me about these folders"), "the next check warns again; Don't warn")
pump(app)
check(ini().get("m365gui", "folder_warning_ignore", fallback="") == folder_safety.key(CLI_DIR),
      "Don't warn: the folder is remembered")
app._check_folders_async(auto=True); pump(app, 1.0)
check(not windows(app, "folder other people"), "a remembered folder: no warning")
app._check_folders_async(auto=False); pump(app, 1.0)
w = windows(app, "folder other people")
labels = [b.cget("text") for b in buttons(w[0])] if w else []
check(len(w) == 1 and "Warn me about these at startup again" in labels, "Help > Check shows it: %s" % labels)
if w:
    press(w[0], "Warn me about these at startup again"); pump(app)
check(app.folder_ignore == [] and ini().get("m365gui", "folder_warning_ignore", fallback="x") == "",
      "warn me again: forgotten")
fake["found"] = []; infos.clear()
app._check_folders_async(auto=False); pump(app, 1.0)
check(infos and "No problem found" in infos[-1][1], "Help > Check with nothing found: says so")
fake["found"] = [OPEN]
app.folder_warning_var.set(False); app._toggle_folder_warning()
check(ini().get("m365gui", "folder_warning") == "false", "switch off: saved")
app._check_folders_async(auto=True); pump(app, 1.0)
check(not windows(app, "folder other people"), "switch off: no startup warning")
app.folder_ignore = ["c:\\100%done"]; app._save_folder_ignore()
check(ini().get("m365gui", "folder_warning_ignore") == "c:\\100%done", "a % in a remembered folder survives")
app.destroy()

calls.clear()
app2 = quiet(m.M365Gui()); pump(app2, 3.0)
check(calls == [] and not windows(app2, "folder other people"), "switch off: the startup check does not run")
t = app2._folder_targets()
check([x[0] for x in t] == ["M365GUI", "m365 CLI", "Node.js"] and t[0][2].endswith("M365GUI.py"),
      "targets: M365GUI.py, the CLI, Node.js")
m.sys.frozen = True
real_reg = m.registry_exe_install
try:
    m.registry_exe_install = lambda: None
    me = dict(OPEN, label="M365GUI", folder="C:\\M365GUI", program="C:\\M365GUI\\M365GUI.exe")
    tx = app2._folder_fix_text([me])
    check("Setup.exe from the Releases page" in tx and "C:\\Program Files\\M365GUI" in tx,
          "packaged, not installed: download Setup.exe")
    m.registry_exe_install = lambda: {"version": "0.28", "location": "C:\\Program Files\\M365GUI"}
    check("already installed in C:\\Program Files\\M365GUI" in app2._folder_fix_text([me]),
          "packaged, Setup.exe copy exists: use that one")
finally:
    del m.sys.frozen
    m.registry_exe_install = real_reg
check(all(ord(c) < 128 for c in app2._folder_fix_text([OPEN])), "fix text is ASCII")
app2.destroy()

# ---- browser version ------------------------------------------------------------------
import m365_web
m365_web.M365_PATH = CLI
info = m365_web.folder_safety_info()
json.dumps(info)
check(info["found"] and info["found"][0]["key"] == folder_safety.key(CLI_DIR)
      and "icacls" in info["commands"], "web: findings and commands")
fake["found"] = []
check(m365_web.folder_safety_info() == {"found": []}, "web: nothing found")
check("folderCheck()" in m365_web.PAGE and "/api/foldersafety" in m365_web.PAGE,
      "web page: the banner code")
print("FAILURES: %d" % len(fails))
