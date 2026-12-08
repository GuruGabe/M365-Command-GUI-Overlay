# test_v026_cli_part_missing.py - v0.26 (12-07-2026): CLI 12.1 without its optional
# package @azure/msal-node-extensions (npm leaves it out when AppLocker blocks its
# install step) fails every command with "Cannot find package
# '@azure/msal-node-extensions'", worded as "Your login has expired". M365GUI now says
# what is really wrong and how to fix it, and does NOT offer a sign-in (it cannot help).
# Also: the two flow tasks no longer say CLI 12.0's 'Invalid UUID' bug is current
# (pnp/cli-microsoft365#7678, fixed in 12.1.0). Stand-in m365; nothing touches a tenant.
import os, sys, json, time, tempfile, threading, http.client
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import m365_setup as s
import m365_catalog as c

fails = []
def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)

# The real answer of CLI 12.1.0 on 12-07-2026 (path shortened).
ERR = ('{"error":"Your login has expired. Sign in again to continue. Cannot find package '
       "'@azure/msal-node-extensions' imported from C:/npm/node_modules/@pnp/"
       'cli-microsoft365/dist/auth/msalCachePlugin.js"}')
check(s.cli_part_missing(ERR) and not s.cli_part_missing("Error: Resource does not exist"),
      "the missing part is recognized (and only that)")
note = s.cli_part_missing_note(ERR)
check("AS ADMINISTRATOR" in note and s.CLI_REINSTALL_COMMAND in note and "Nothing was changed" in note,
      "the note says how to fix it")
check(s.cli_part_missing_note("Error: something else") == "", "no note for other errors")
check(not s.setup_can_fix(ERR + " invalid_grant"), "Set up the CLI is not offered (signing in cannot help)")
check(s.setup_can_fix("Log in to Microsoft 365 first"), "...but still for a real sign-in problem")
check(all(ord(ch) < 128 for ch in note), "ASCII only")

# ---- the top bar ------------------------------------------------------------------------
import M365GUI as m
line = m.account_text("m365", lambda argv: (1, ERR))
check("missing a part" in line and s.CLI_REINSTALL_COMMAND in line, "top bar: " + line)
check(not s.needs_window(line), "the Set up window does not open by itself for it")
check(m.account_text("m365", lambda argv: (0, '{"connectedAs": "a@contoso.com"}'))
      == "Signed in as: a@contoso.com", "a working CLI is unchanged")

# ---- the flow tasks (#7678 fixed in CLI 12.1.0) -----------------------------------------------
flows = [t for t in c.TASKS["Power Platform"] if t["name"] in ("Owners of a flow", "Run history of a flow")]
check(len(flows) == 2 and all("before 12.1" in t["desc"] and "fixed in 12.1.0" in t["desc"] for t in flows),
      "flow tasks: 'Invalid UUID' only before CLI 12.1")
check(not any("(v11.11 and v12.0) refuses" in t["desc"] for ts in c.TASKS.values() for t in ts),
      "the old wording is gone")

# ---- the browser version, with a stand-in m365 that answers like the broken CLI ------------
import m365_web as w
tmp = tempfile.mkdtemp(prefix="m365_v026_")
FAKE = os.path.join(tmp, "fake_m365.py")
with open(FAKE, "w") as h:
    h.write("import sys\nsys.stdout.write(%r + '\\n')\nsys.exit(1)\n" % ERR)
w.invocation = lambda argv: [sys.executable, FAKE] + list(argv)
w.M365_PATH = "m365"
m.DATA_DIR, m.LOG_DIR = tmp, os.path.join(tmp, "Logs")
server = w.make_server(0)
PORT = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()

def req(method, path, body=None):
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30)
    headers = {"Host": "127.0.0.1:%d" % PORT, "X-M365Web-Token": w.SESSION_TOKEN}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    conn.request(method, path, body=data, headers=headers)
    return json.loads(conn.getresponse().read())

b = req("POST", "/api/run", {"custom": "m365 entra user list"})
text, st, end, since = "", {}, time.time() + 30, 0
while time.time() < end:
    st = req("GET", "/api/job?job=%s&since=%d" % (b.get("job"), since))
    text += "".join(st["lines"])
    since = st["next"]
    if st["done"]:
        break
    time.sleep(0.1)
check(st.get("rc") == 1 and "AS ADMINISTRATOR" in text, "browser: the fix is shown after the failed run")
check(not st.get("setup"), "browser: Set up the CLI is not offered")
server.shutdown()

# ---- the desktop window (hidden) ---------------------------------------------------------------
m.INI_PATH, m.TASKLISTS_PATH = os.path.join(tmp, "m365gui.ini"), os.path.join(tmp, "t.json")
m.find_m365 = lambda saved: "m365"
m.M365Gui._startup_checks = lambda self: None
m.M365Gui._refresh_account = lambda self: None
app = m.M365Gui()
app.withdraw()
app.update()
app._build_invocation = lambda argv: [sys.executable, FAKE]
offered = []
app._offer_setup = lambda *a, **k: offered.append(1)
for parent in app.tree.get_children(""):
    for child in app.tree.get_children(parent):
        if app.tree.item(child, "text") == "List users":
            app.tree.selection_set(child)
app.update()
app._preview()
app._run()
end = time.time() + 60
while time.time() < end:
    app.update()
    if str(app.run_button.cget("state")) == "normal" and app.running_proc is None:
        break
    time.sleep(0.05)
app.update()
out = app.output_box.get("1.0", "end")
check("AS ADMINISTRATOR" in out and "Tip: if the error is unclear" not in out,
      "desktop: the fix is shown instead of the generic tip")
check(not offered, "desktop: Set up the CLI is not offered")
app.destroy()

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
