# test_v031_dash_and_questions.py - v0.31 (12-29-2026): two ways a command went
# wrong. (1) A value that starts with a dash reached the CLI empty: its parser
# read '-Abc1' as the options A, b, c, 1. (2) When a name fits two items the CLI
# asks "Please choose one:"; nobody can answer, and the CLI ended with a Node.js
# warning. Now the choices and a note are shown.
# Nothing here talks to Microsoft 365.
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import m365_catalog as c
import m365_setup as s
import m365_web as w
import M365GUI as app

fails = []
def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)

# ---- 1. dashes ------------------------------------------------------------------------------
def build(section_word, name, values):
    for tasks in c.TASKS.values():
        for task in tasks:
            if task["name"] == name:
                return c.build_command(task, values)
    raise SystemExit("no task " + name)

for password in ("-Abc1!", "--Abc1", "-a", "-Ab c1", "-5"):
    shown, argv, err = build("", "Reset password", {"email": "a@contoso.com", "password": password})
    check(not err and "--newPassword=" + password in argv, "Reset password with %r" % password)
    check(c.split_command(shown) == argv, "the shown command means the same for %r" % password)
    check(password.split()[-1] not in c.redact_secrets("m365 " + shown), "%r is masked in the log" % password)
_s, argv, _e = build("", "Reset password", {"email": "a@contoso.com", "password": "Abc-1!"})
check(argv[-2:] == ["--newPassword", "Abc-1!"], "other values are sent as before")

for argv, want in (
        (["entra", "user", "set", "--newPassword", "-Abc1", "--forceChangePasswordNextSignIn"],
         ["entra", "user", "set", "--newPassword=-Abc1", "--forceChangePasswordNextSignIn"]),
        (["x", "--autoReplyInternalMessage", "- one\n- two"], ["x", "--autoReplyInternalMessage=- one\n- two"]),
        (["x", "--force", "--output", "json"],) * 2, (["x", "--force", "-o", "json"],) * 2,
        (["x", "--name", "-"],) * 2, (["x", "--a=b", "c-d"],) * 2, ([],) * 2):
    check(c.join_dash_values(argv) == want, "words: %r" % argv)
check(app.build_invocation("m365", ["x", "--description", "- a"])[-1] == "--description=- a",
      "every command goes through it, guided workflows too")

for words in (["entra", "group", "set", "--description", 'the "old" one'], ["x", "--d=-a b", "--f"],
              ["x", "--q", "[?a=='b c'].{n:x}"], ["x", "--p", "C:\\a b\\", "--n", "y z"], ["x", "--d", '-"a b"']):
    text = " ".join(c.quote_if_needed(a) for a in words)
    check(c.split_command(text) == words, "shown and read back: %s" % text)
for secret in ("a \"b\" cc", "-a \"b\" cc", "a b\\"):
    line = "m365 x --password " + c.quote_if_needed(secret) + " --displayName \"Pat Doe\""
    if secret.startswith("-"):
        line = line.replace("--password ", "--password=", 1)
    check("cc" not in c.redact_secrets(line) and "b" not in c.redact_secrets(line)
          and "Pat Doe" in c.redact_secrets(line), "masked completely: %r" % secret)

# ---- 2. a question ----------------------------------------------------------------------------
tmp = tempfile.mkdtemp(prefix="m365_v031_")
fake = os.path.join(tmp, "fake_m365.py")
with open(fake, "w", encoding="utf-8") as fh:
    fh.write('''import sys, time
sys.stderr.reconfigure(encoding="utf-8")
noise = "Warning: Detected unsettled top-level await at file:///x.js:4\\nawait (async () => {\\n^\\n\\x1b[G"
if "ask" in sys.argv:
    sys.stderr.write("\\U0001f336\\ufe0f  Multiple groups with name 'Test' found. \\n? Please choose one:\\n"
                     "\\u276f id-1\\n  id-2\\n\\n\\x1b[?25l navigate - select" + noise)
    sys.exit(1)
if "param" in sys.argv:
    sys.stderr.write("\\U0001f336\\ufe0f  Provide values for the following parameters:\\n? name: " + noise)
    sys.exit(1)
sys.stdout.write('{"body": "Please choose one:"}\\nPlease note\\n')
''')
fake_run = lambda argv: [sys.executable, fake] + list(argv)
w.invocation = fake_run
app.LOG_DIR = os.path.join(tmp, "Logs")
for kind, save in (("ask", None), ("param", None), ("ask", "csv")):
    job = w.Job()
    w.run_command(job, [kind], save_fmt=save)
    out = "".join(job.lines)
    check(s.QUESTION_NOTE in out and "unsettled" not in out and job.rc == 1
          and not getattr(job, "file", None), "browser: a question (%s, save %s) gives the note, not the warning" % (kind, save))
    if kind == "ask" and not save:
        check("id-1" in out and "id-2" in out and "navigate" not in out and "async" not in out, "the choices are shown")
rc, out = w.capture_row(["ask"])
check(rc != 0 and out.startswith(s.QUESTION_NOTE), "a CSV row fails with the note first")
rc, out = w.capture_row(["fine"])
check(rc == 0 and out.replace("\r", "") == '{"body": "Please choose one:"}\nPlease note\n',
      "ordinary output, also with those words in it, is unchanged")

class Window(object):
    running_proc = None
    _build_invocation = staticmethod(fake_run)
rc, out = app.M365Gui._capture(Window(), ["ask"]) if hasattr(app, "M365Gui") else (None, "")
check(rc not in (0, None) and out.startswith(s.QUESTION_NOTE), "desktop: a CSV row fails with the note first")

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
