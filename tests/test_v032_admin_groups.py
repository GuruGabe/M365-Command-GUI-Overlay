# test_v032_admin_groups.py - v0.32: 'Who holds admin roles' also lists and checks
# the people who are administrators through a group. A fake m365 answers; nothing runs.
import csv, json, os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import m365_workflows as wf
fails = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def thing(kind, ident, **more):
    return dict({"@odata.type": "#microsoft.graph." + kind, "id": ident, "displayName": ident.upper()}, **more)


def person(n):
    return thing("user", "u%d" % n, userPrincipalName="u%d@contoso.com" % n, accountEnabled=n != 3)


def play(holders, members=(), refuse=False):
    calls, said = [], []

    def run(argv):
        calls.append(argv)
        if argv[:3] == ["entra", "user", "registrationdetails"]:
            ids = argv[argv.index("--userIds") + 1].split(",")
            return 0, json.dumps([{"id": i, "isMfaRegistered": i != "u2", "methodsRegistered": []} for i in ids])
        url = argv[2]
        if "roleAssignments" in url:
            return 0, json.dumps({"value": [{"roleDefinitionId": role, "directoryScopeId": "/", "principal": who}
                                            for role, who in holders]})
        if "roleDefinitions" in url:
            return 0, json.dumps({"value": [{"id": "ga", "displayName": "Global Administrator"},
                                            {"id": "hd", "displayName": "Helpdesk Administrator"}]})
        if "transitiveMembers" in url:
            if refuse:
                return 1, json.dumps({"error": "Insufficient privileges"})
            if "skip" in url:
                return 0, json.dumps({"value": members[1:]})
            return 0, json.dumps({"value": members[:1], "@odata.nextLink": url + "&$skiptoken=x"})
        if "signInActivity" in url:
            return 0, json.dumps({"signInActivity": {"lastSuccessfulSignInDateTime": "2026-12-28T00:00:00Z"}})
        return 1, json.dumps({"error": "unexpected " + url})

    result = wf.admin_roles(run, said.append, lambda: False, {"apps": "Yes"}, tempfile.mkdtemp(prefix="m365_adm_"))
    with open(os.path.join(result["folder"], "admin-roles.csv"), encoding="utf-8", newline="") as handle:
        return result, "".join(said), calls, list(csv.DictReader(handle))


team = thing("group", "team")
inside = [person(1), person(2), person(3), thing("group", "nested"), thing("device", "pc")]
result, said, calls, rows = play([("ga", team), ("ga", person(1)), ("hd", team)], inside)
by = [(r["role"][:6], r["name"], r["through group"]) for r in rows]
check(result["ok"] and result["assignments"] == 3 and "DONE: 3 assignment(s)" in said, "three assignments, DONE")
check(by.count(("Global", "U2", "TEAM")) == 1 and by.count(("Helpde", "U2", "TEAM")) == 1
      and ("Global", "U1", "") in by and not any(n in ("NESTED", "PC") for _r, n, _v in by),
      "every person in the group, from both pages; no groups or devices as people")
check(sum("transitiveMembers" in str(c) for c in calls) == 2, "a group with two roles is read once (two pages)")
check("Global Administrators: 3 people" in said and "3 people +" not in said, "a person who has it twice counts once, the group is not added")
check("U2 (u2@contoso.com) is an administrator only through the group TEAM" in said
      and "U1 (u1@contoso.com) is an administrator only" not in said, "only through a group: named")
check("Global Administrator U2 (u2@contoso.com) has NO MFA" in said and "U3 (u3@contoso.com) is blocked" in said,
      "MFA and blocked accounts are checked for them too")
result, said, calls, rows = play([("ga", team)], refuse=True)
check(not result["ok"] and "NOT COMPLETE" in said and "TEAM could not be read" in said
      and "Insufficient privileges" in said and "at least two" not in said, "members refused: NOT COMPLETE, no advice")
result, said, calls, rows = play([("ga", person(1))])
check(result["ok"] and "at least two" in said and "through the group" not in said, "no groups: as before")
print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
