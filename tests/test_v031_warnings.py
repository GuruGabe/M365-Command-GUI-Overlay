# test_v031_warnings.py - tasks that take more with them than their name says
# show that in the "Are you sure?" question, on the desktop and in the browser.
# No window, no CLI. Read the FAILURES line.
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import m365_catalog as c
fails = []


def check(ok, name):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


tasks = {t["name"]: t for ts in c.TASKS.values() for t in ts}
site, group = tasks["Delete a site (DESTRUCTIVE)"], tasks["Delete group (DESTRUCTIVE)"]
check("WHOLE Team" in site["warning"] and "WHOLE Team" in site["desc"] and "30 days" in site["warning"],
      "Delete a site: the Team goes too, 30 days")
check("Team" in group["warning"] and "30 days" in group["desc"], "Delete group: the Team goes too")
check(all(t["destructive"] for t in tasks.values() if t.get("warning")), "a warning needs a question to stand in")
check("Restore a deleted Microsoft 365 group" in tasks["Restore a deleted site"]["desc"]
      and "Restore a deleted Microsoft 365 group" in tasks, "Restore a deleted site: names the right task")
desktop = open(os.path.join(ROOT, "M365GUI.py"), encoding="utf-8").read()
web = open(os.path.join(ROOT, "m365_web.py"), encoding="utf-8").read()
check(desktop.count('get("warning")') >= 3, "desktop: one run and CSV rows show it")
check(web.count("CUR.t.warning?CUR.t.warning") == 2 and '"warning": t.get("warning", "")' in web,
      "browser: one run and CSV rows show it")


print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
