# test_v032_reports.py - the 0.32 lists, reports and the note for an empty result.
# No window, no CLI: a stand-in program plays the CLI. Read the FAILURES line.
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import m365_catalog as c
import m365_setup as s
import m365_web as w
fails = []


def check(ok, name):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


tasks = {t["name"]: t for ts in c.TASKS.values() for t in ts}


def argv(name, **values):
    _shown, words, error = c.build_command(tasks[name], values)
    check(not error, name + ": builds")
    return words


def query(words):
    return words[words.index("--query") + 1]


issues = argv("Current service issues", service="Microsoft Teams")
check(issues[4:6] == ["--service", "Microsoft Teams"] and "[?isResolved==`false`]" in query(issues)
      and issues[-2:] == ["--output", "text"], "open issues of one service, the filter is ONE argument")
check("--service" not in argv("Current service issues"), "no service: all of them")
past = query(argv("Service issues of the past year (solved ones too)"))
check("isResolved==" not in past and "solved:isResolved" in past, "past year: solved ones too, with a column")
check("act_by:actionRequiredByDateTime" in query(argv("Message center updates")), "message center: the date to act by")
for name, period in (("Mail apps used - per person", "D30"), ("SharePoint activity - per person", "D30"),
                     ("Microsoft 365 groups and Teams - last activity", "D180")):
    box = tasks[name]["fields"][0]
    check(argv(name, period=box["default"])[-4:] == ["--period", period, "--output", "csv"]
          and not tasks[name]["destructive"], name + ": read-only, " + period)

mail = argv("Messages in a user's mail folder", email="ann@contoso.com", folder="inbox", start="2026-12-01", end="2026-12-08")
check(mail[7:11] == ["--startTime", "2026-12-01", "--endTime", "2026-12-08"] and "from:from.emailAddress.address" in query(mail),
      "messages: dates, and who sent them")
check("start_utc:start.dateTime" in query(argv("A user's calendar events", email="ann@contoso.com")), "events: with dates")
check("type:membershipType" in query(argv("List a Team's channels", team="Staff")), "channels: private or shared")
for name, box in (("Rename user (display / first / last name)", "first"), ("Set job title / department / office", "dept"),
                  ("Rename a group / change its description", "desc")):
    key = tasks[name]["fields"][0]["key"]
    check(bool(c.build_command(tasks[name], {key: "ann@contoso.com"})[2])
          and not c.build_command(tasks[name], {key: "ann@contoso.com", box: "New"})[2], name + ": needs one box")
audit = argv("Search the audit log", ctype="Exchange", start="12-24-2026", end="12/25/2026")
check(audit[5:9] == ["--startTime", "2026-12-24", "--endTime", "2026-12-25"], "dates: MM-DD-YYYY becomes YYYY-MM-DD")
check([c.iso_date(x) for x in ("2026-12-24", "1/5/2027", "24-12-2026", "today", "")]
      == ["2026-12-24", "2027-01-05", "24-12-2026", "today", ""], "dates: anything else stays as typed")
check("Add a site collection admin" in s.failure_note("Error: Attempted to perform an unauthorized operation.")
      and "Add a site collection admin" in tasks, "not an admin of the site: names the task that fixes it")
check("missing a part" in s.failure_note("Cannot find package '@azure/msal-node-extensions'")
      and s.failure_note("Error: something else") == "", "the old note still works, no note for unknown errors")
restore = tasks["Restore a deleted Microsoft 365 group"]
check(c.build_command(restore, {"deleted": "", "id": ""}, "")[2] == "Fill in the name or the id.", "restore asks for one of the two")
check(c.build_command(restore, {"deleted": "Old Team", "id": ""}, "")[1][-2:] == ["--displayName", "Old Team"], "restore by name")
for name, words in (("Permanently delete a user from the recycle bin (DESTRUCTIVE)", "NOT be undone"),
                    ("Empty the user recycle bin (DESTRUCTIVE)", "EVERY user"), ("Delete a Team (DESTRUCTIVE)", "30 days")):
    check(words in tasks[name]["warning"], name + ": the question says what is lost")
for task in tasks.values():                 # every --query stays one argument with matching brackets
    found = re.search(r'--query "([^"]*)"', task["template"])
    if "--query" in task["template"]:
        check(bool(found) and all(found.group(1).count(a) == found.group(1).count(b) for a, b in ("[]", "{}", "()")),
              "query in one piece: " + task["name"])
check(s.empty_note(["spo", "hubsite", "list", "--output", "text"], False).startswith("Nothing found"), "empty list")
check(s.empty_note(["entra", "user", "set", "--userName", "list"], False).startswith("Done."), "a change that worked")
check(s.empty_note(["spo", "hubsite", "list"], True) == "", "with output: no note")


CODE = {"denied": "print('Error: Attempted to perform an unauthorized operation.'); raise SystemExit(1)", "empty": "print()", "full": "print('a  b')", "bad": "print('Error: no'); raise SystemExit(1)"}
w.invocation = lambda words: [sys.executable, "-I", "-c", CODE[words[-1]]]


def browser(*words, **options):
    job = w.Job()
    w.run_command(job, list(words), **options)
    return "".join(job.lines)


check("Nothing found" in browser("spo", "hubsite", "list", "--x", "empty"), "browser: an empty list says so")
check("Done. The command worked" in browser("entra", "user", "set", "--x", "empty"), "browser: a silent change says so")
check("Nothing found" not in browser("spo", "hubsite", "list", "--x", "full"), "browser: a list with rows has no note")
text = browser("spo", "hubsite", "list", "--x", "bad")
check("Nothing found" not in text and "[exit code 1]" in text, "browser: an error has no note")
check("not an admin of this SharePoint site" in browser("spo", "list", "list", "--x", "denied"), "browser: explained")
desktop = open(os.path.join(ROOT, "M365GUI.py"), encoding="utf-8").read()
check(desktop.count("printed = ") == 3 and "note = m365_setup.empty_note(argv, printed)" in desktop,
      "desktop: the same note")

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
