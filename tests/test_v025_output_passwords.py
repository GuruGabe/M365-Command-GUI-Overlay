# test_v025_output_passwords.py - v0.25 (11-18-2026): a password in a command's
# OUTPUT never reaches the session log. 'm365 entra user add' prints the new user
# with the password added (CLI 12.0.0 user-add.js: user.password = ...;
# logger.log(user)), also when the password was typed - found in a live run.
# The window still shows the output; the log file gets ********.
import os, sys, time, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import m365_catalog as c

fails = []
def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)

R = c.redact_secrets
check(R('  "password": "Ab1!x\\"yz",') == '  "password": "********",', "JSON output (with an escaped quote)")
check(R('{"id": "1", "password": "Qw3$e", "upn": "a@x"}') == '{"id": "1", "password": "********", "upn": "a@x"}',
      "JSON on one line: only the password value")
check(R("password             : Zz9!pw x") == "password             : ********", "text output")
check(R('"PassWord":"p1"') == '"PassWord":"********"', "any capitals, no spaces")
for keep in ('"passwordPolicies": "DisablePasswordExpiration"', "passwordPolicies     : None",
             '"passwordProfile": null', "lastPasswordChangeDateTime: 2026-11-18T07:39:30Z",
             "Check a password against the policy"):
    check(R(keep) == keep, "left alone: %r" % keep)
check(R("m365 entra user add --password Qq1!q") == "m365 entra user add --password ********",
      "the command line is still masked")

# ---- the desktop window (hidden): the session log -----------------------------------
import M365GUI as m
tmp = tempfile.mkdtemp(prefix="m365gui_outpw_")
m.INI_PATH, m.TASKLISTS_PATH = os.path.join(tmp, "m365gui.ini"), os.path.join(tmp, "t.json")
m.LOG_DIR = os.path.join(tmp, "Logs")
m.find_m365 = lambda saved: "m365"
m.M365Gui._startup_checks = lambda self: None
m.M365Gui._refresh_account = lambda self: None
m.messagebox.askyesno = lambda *a, **k: True
app = m.M365Gui()
app.withdraw()
app.update()
SECRET = "Typed-Secret9!"
# A stand-in m365 that answers like 'entra user add' does.
app._build_invocation = lambda argv: [sys.executable, "-c",
                                      "print('{'); print('  \"id\": \"1\",'); "
                                      "print('  \"password\": \"%s\"'); print('}')" % SECRET]
app._capture = lambda argv: (0, "")
for parent in app.tree.get_children(""):
    for child in app.tree.get_children(parent):
        if app.tree.item(child, "text") == "Create user":
            app.tree.selection_set(child)
app.update()
fields = dict(app.field_vars)
fields["display"].set("Pat Smith")
fields["email"].set("p@contoso.com")
fields["password"].set(SECRET)
app._preview()
app._run()
end = time.time() + 60
while time.time() < end:
    app.update()
    if str(app.run_button.cget("state")) == "normal" and app.running_proc is None:
        break
    time.sleep(0.05)
app.update()
shown = app.output_box.get("1.0", "end")
log = open(app.log_path, encoding="utf-8").read()
check(SECRET in shown, "the window shows the CLI's answer as it came")
check(SECRET not in log and '"password": "********"' in log, "the session log masks it (command and output)")
app.destroy()

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
