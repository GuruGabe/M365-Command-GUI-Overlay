# test_v032_external_users.py - v0.32: 'External (guest) users files were shared
# with' reads every page. One 'spo externaluser list' gives only 10 people, 50 at
# most, without saying so. A fake m365 answers like Microsoft (also the error for
# a page after the last one). No tenant is contacted.
import csv, json, os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import m365_catalog as c
import m365_workflows as wf
fails = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


END = ("If position is greater than zero, it must be less than the number of external users "
       "that match the search criteria\\r\\nParameter name: position")


def play(total, site="", fail_at=None, stop_after=None, same=False):
    calls, said = [], []

    def run(argv):
        calls.append(argv)
        size = int(argv[argv.index("--pageSize") + 1])
        start = 0 if same else int(argv[argv.index("--position") + 1])
        if fail_at is not None and len(calls) == fail_at:
            return 1, json.dumps({"error": "Access denied"})
        if start and start >= total:
            return 1, json.dumps({"error": END})
        return 0, json.dumps([{"UniqueId": "U%d" % i, "DisplayName": "Person %d" % i,
                               "InvitedAs": "p%d@example.com" % i, "WhenCreated": "2026-12-01T00:00:00Z"}
                              for i in range(start, min(total, start + size))])

    result = wf.external_users(run, said.append, lambda: stop_after is not None and len(calls) >= stop_after,
                               {"url": site}, tempfile.mkdtemp(prefix="m365_ext_"))
    rows = []
    if result["folder"]:
        with open(os.path.join(result["folder"], "external-users.csv"), encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
    return result, "".join(said), calls, rows


for total, pages in ((0, 1), (3, 1), (49, 1), (50, 2), (51, 2), (100, 3), (137, 3)):
    result, said, calls, rows = play(total)
    check(result["ok"] and result["people"] == len(rows) == total and len(calls) == pages
          and "DONE: %d external" % total in said, "%d people: all of them, %d page(s)" % (total, pages))
result, said, calls, rows = play(3, site="https://contoso.sharepoint.com/sites/x")
check(all(a[-4:] == ["--siteUrl", "https://contoso.sharepoint.com/sites/x", "--output", "json"] for a in calls),
      "one site: passed on")
result, said, calls, rows = play(137, fail_at=1)
check(not result["ok"] and "Access denied" in result["error"] and "DONE" not in said and not result["folder"],
      "refused at once: an error, not an empty list")
result, said, calls, rows = play(137, fail_at=2)
check(not result["ok"] and len(rows) == 50 and "NOT COMPLETE" in said and "Access denied" in said,
      "refused half way: NOT COMPLETE, with what was read")
result, said, calls, rows = play(137, stop_after=1)
check(not result["ok"] and "NOT COMPLETE: 50" in said, "Stop: NOT COMPLETE")
result, said, calls, rows = play(137, same=True)
check(len(calls) == 2 and len(rows) == 50, "the same page again and again does not run for ever")
task = next(x for ts in c.TASKS.values() for x in ts if x["workflow"] == "external_users")
check(not task["destructive"] and "read-only" in c.WORKFLOW_PLANS["external_users"], "catalog: read-only, with a plan")
for front in ("M365GUI.py", "m365_web.py"):
    with open(os.path.join(ROOT, front), encoding="utf-8") as handle:
        check("external_users(" in handle.read(), front + " runs it")
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
