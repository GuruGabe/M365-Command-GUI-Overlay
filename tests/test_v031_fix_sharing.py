# test_v031_fix_sharing.py - v0.31 (12-29-2026): remove sharing links and change
# Team settings. A fake m365 keeps the links in memory. Checks: exact commands,
# DESTRUCTIVE marks, 'choose at least one' on settings tasks, the Team ID
# Pick... list, and the guided 'Remove sharing links from the files in a
# folder': record first, nothing removed on No / Stop / a listing error, only
# the chosen kind removed, each file read again, link addresses never shown.
import csv, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import m365_catalog as c
import m365_workflows as wf
import m365_web as w

fails = []
def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)

URL = "https://contoso.sharepoint.com/sites/Team"
TEAMS, SP = "Teams / M365 Groups", "SharePoint"
TID = "11111111-2222-3333-4444-555555555555"
FILE, DIR = "/sites/Team/Shared Documents/a b.docx", "/sites/Team/Shared Documents/P"
def task(section, name):
    found = [t for t in c.TASKS[section] if t["name"] == name]
    check(len(found) == 1, name + ": there once")
    return found[0]

EXPECT = [
 (TEAMS, "Change what guests can do in a Team", {"teamid": TID, "create": "false"},
  ["teams", "guestsettings", "set", "--teamId", TID, "--allowCreateUpdateChannels", "false"], False),
 (TEAMS, "Change what members can do in a Team", {"teamid": TID, "delete": "false", "tabs": "true"},
  ["teams", "membersettings", "set", "--teamId", TID, "--allowDeleteChannels", "false",
   "--allowCreateUpdateRemoveTabs", "true"], False),
 (TEAMS, "Change a Team's message settings", {"teamid": TID, "ownerdelete": "true", "teamat": "false"},
  ["teams", "messagingsettings", "set", "--teamId", TID, "--allowOwnerDeleteMessages", "true",
   "--allowTeamMentions", "false"], False),
 (TEAMS, "Change a Team's GIF, sticker and meme settings", {"teamid": TID, "gifs": "true", "rating": "Strict"},
  ["teams", "funsettings", "set", "--teamId", TID, "--allowGiphy", "true",
   "--giphyContentRating", "Strict"], False),
 (TEAMS, "Make a Team private or public", {"teamid": TID, "visibility": "Private"},
  ["teams", "team", "set", "--id", TID, "--visibility", "Private"], False),
 (SP, "Remove 'anyone' links from a file (DESTRUCTIVE)", {"url": URL, "file": FILE},
  ["spo", "file", "sharinglink", "clear", "--webUrl", URL, "--fileUrl", FILE,
   "--scope", "anonymous", "--force"], True),
 (SP, "Remove every sharing link from a file (DESTRUCTIVE)", {"url": URL, "file": FILE},
  ["spo", "file", "sharinglink", "clear", "--webUrl", URL, "--fileUrl", FILE, "--force"], True),
 (SP, "Remove 'anyone' links from a folder (DESTRUCTIVE)", {"url": URL, "folder": DIR},
  ["spo", "folder", "sharinglink", "clear", "--webUrl", URL, "--folderUrl", DIR,
   "--scope", "anonymous", "--force"], True),
 (SP, "Remove every sharing link from a folder (DESTRUCTIVE)", {"url": URL, "folder": DIR},
  ["spo", "folder", "sharinglink", "clear", "--webUrl", URL, "--folderUrl", DIR, "--force"], True),
]
for section, name, values, want, destructive in EXPECT:
    t = task(section, name)
    _s, argv, err = c.build_command(t, values, section)
    check(not err and argv == want, "%s: %r %s" % (name, argv, err))
    check(bool(t["destructive"]) == destructive, name + ": destructive = %s" % destructive)
    for f in t["fields"]:
        if f["required"]:
            check(bool(c.build_command(t, dict(values, **{f["key"]: ""}), section)[2]),
                  "%s: '%s' is required" % (name, f["key"]))
    if t.get("need_one"):
        optional = [f["key"] for f in t["fields"] if not f["required"]]
        check(sorted(t["need_one"]) == sorted(optional), name + ": need_one lists every optional box")
        _s, argv, err = c.build_command(t, {"teamid": TID}, section)
        check(argv == [] and "at least one" in err, name + ": every box blank is refused")
        for f in t["fields"]:
            if not f["required"]:
                check("(blank = no change)" in f["label"] and f["choices"][0] == "",
                      "%s: %s starts blank = no change" % (name, f["key"]))
    if section == TEAMS:
        check(c.picker_kind(section, t, t["fields"][0]) == "team", name + ": Team ID has a Pick... list")

# ---- the Team list ------------------------------------------------------------
data = [{"id": TID, "displayName": "Math"}, {"id": "9" * 8 + TID[8:], "displayName": "Math"},
        {"id": "", "displayName": "no id"}, None]
got = c.team_choices(data, "math")
check(len(got) == 2 and got[0][1] != got[1][1] and "[11111111]" in str(got), "two Teams of one name can be told apart")
check(c.team_choices(data, "zzz") == [] and c.team_choices(None, "") == [], "no match / no list = empty")
check(c.TEAM_LIST_COMMAND == ["teams", "team", "list", "--output", "json"], "the list command only reads")
asked = []
w.capture = lambda argv, timeout=0: (asked.append(argv), (0, json.dumps(data[:2])))[1]
w.GROUP_CACHE["teams"] = None
r1, r2 = w.api_pick({"kind": "team", "text": ""}), w.api_pick({"kind": "team", "text": "math"})
check(len(r1.get("choices", [])) == 2 and len(r2["choices"]) == 2 and len(asked) == 1,
      "browser: Teams loaded once, then searched")
w.GROUP_CACHE["teams"] = None
w.capture = lambda argv, timeout=0: (1, "Error: Access denied")
check("Access denied" in w.api_pick({"kind": "team", "text": ""}).get("error", ""), "browser: a failure is shown")
web = open(os.path.join(os.path.dirname(HERE), "m365_web.py"), encoding="utf-8").read()
check(web.count('GROUP_CACHE["teams"] = None') == 2 == web.count('GROUP_CACHE["groups"] = None'),
      "browser: the Team list is forgotten with the group list (other tenant)")

# ---- the guided removal ---------------------------------------------------------
SECRET = "https://contoso.sharepoint.com/:w:/s/Team/SECRETADDRESS"
def link(scope, kind):
    return {"id": scope + kind, "roles": ["read"], "link": {"scope": scope, "type": kind, "webUrl": SECRET}}

class Fake:
    def __init__(self, sticky=(), clear_fails=(), list_fails=(), stop_after=None):
        self.calls, self.sticky, self.clear_fails = [], sticky, clear_fails
        self.list_fails, self.stop_after, self.stopped = list_fails, stop_after, False
        self.links = {"f1": [link("anonymous", "edit"), link("users", "view")],
                      "f2": [link("anonymous", "view")], "f3": [link("organization", "view")], "f4": []}
        # SharePoint's own link on everything shared; clear never removes it
        # (live 12-29-2026). f5 has nothing else: it must not count as shared.
        self.own, self.links["f5"] = link("existingAccess", "view"), []
    def run(self, argv):
        self.calls.append(argv)
        if argv[:3] == ["spo", "file", "list"]:
            return 0, json.dumps([{"UniqueId": k, "ServerRelativeUrl": "/sites/Team/D/%s.docx" % k}
                                  for k in self.links])
        fid = argv[argv.index("--fileId") + 1]
        scope = argv[argv.index("--scope") + 1] if "--scope" in argv else None
        match = lambda l: scope is None or l["link"]["scope"] == scope
        if argv[3] == "list":
            if fid in self.list_fails:
                return 1, "Error: Access denied"
            return 0, json.dumps([l for l in self.links[fid] + [self.own] if match(l)])
        assert argv[3] == "clear" and argv[-1] == "--force", argv
        if self.stop_after and sum(a[3:4] == ["clear"] for a in self.calls) >= self.stop_after:
            self.stopped = True
        if fid in self.clear_fails:
            return 1, "Error: Access denied"
        if fid not in self.sticky:
            self.links[fid] = [l for l in self.links[fid] if not match(l)]
        return 0, ""
    def cleared(self):
        return [a[a.index("--fileId") + 1] for a in self.calls if a[3:4] == ["clear"]]

def go(fake, kind=c.SHARE_ANYONE, answer=True):
    lines, questions = [], []
    def confirm(q):
        questions.append((q, len(fake.cleared()), os.listdir(tmp)))
        return answer
    tmp = tempfile.mkdtemp(prefix="m365rm_")
    r = wf.remove_links(fake.run, lines.append, confirm, lambda: fake.stopped,
                        {"url": URL + "/", "folder": "Shared Documents", "subfolders": "Yes", "kind": kind}, tmp)
    return r, "".join(lines), questions

t = task(SP, "Remove sharing links from the files in a folder (DESTRUCTIVE)")
check(t["destructive"] and t["workflow"] == "remove_links" and "remove_links" in c.WORKFLOW_PLANS,
      "guided task: destructive, has its plan")
check([f["default"] for f in t["fields"] if f["key"] == "kind"] == [c.SHARE_ANYONE], "starts at 'anyone' links only")
check(not c.bulk_available(t), "no CSV run for a guided task")

fk = Fake(); r, text, q = go(fk)
check(r["ok"] and r["cleared"] == 2 and fk.cleared() == ["f1", "f2"], "removed from the 2 files with 'anyone' links: %r" % r)
check([l["link"]["scope"] for l in fk.links["f1"]] == ["users"] and len(fk.links["f3"]) == 1,
      "links for people and the organization stay")
check(len(q) == 1 and q[0][1] == 0 and len(q[0][2]) == 1 and "2 'anyone with the link' link(s) from 2 file(s)" in q[0][0],
      "asks once, before removing, after the record is saved")
rows = list(csv.reader(open(os.path.join(r["folder"], "links-removed.csv"), encoding="utf-8")))
check(len(rows) == 3 and all(x[2] == "removed" for x in rows[1:]), "links-removed.csv lists both files")
before = open(os.path.join(r["folder"], "shared-links.csv"), encoding="utf-8").read()
check("f1.docx" in before and "SECRET" not in before + text + str(rows) + q[0][0], "no link address anywhere")

fk = Fake(); r, text, q = go(fk, c.SHARE_ALL)
check(r["ok"] and fk.cleared() == ["f1", "f2", "f3"] and not any(fk.links.values())
      and all("--scope" not in a for a in fk.calls), "every kind: all links go, no --scope")
check("existingAccess" not in text and r["links"] == 4, "SharePoint's own links are not counted or listed: %r" % r)
fk = Fake(); r, text, q = go(fk, answer=False)
check(not fk.cleared() and not r["ok"] and "No links were removed" in text, "No = nothing removed")
fk = Fake(); fk.links = {"f4": []}; r, text, q = go(fk)
check(r["ok"] and not q and "Nothing was changed" in text, "no links: no question")
fk = Fake(sticky=("f1",), clear_fails=("f2",)); r, text, q = go(fk)
check(not r["ok"] and r["left"] == 1 and r["failed"] == 1 and "STILL THERE" in text and "Access denied" in text,
      "a link that stays and a refused file are reported: %r" % r)
fk = Fake(stop_after=1); r, text, q = go(fk)
check(fk.cleared() == ["f1"] and "[Stopped" in text and not r["ok"], "Stop ends it after the current file")
fk = Fake(list_fails=("f2",)); r, text, q = go(fk)
check(fk.cleared() == ["f1"] and not r["ok"] and "could not be checked" in text, "an unread file is not touched and is named")
fk = Fake(); fk.run = lambda argv: (1, "Error: no such folder"); r, text, q = go(fk)
check(not q and r["error"] and not r["ok"], "a listing error stops it before the question")

# v0.32: a folder with more files than are checked is not reported as finished.
limit, wf.SHARE_MAX_FILES = wf.SHARE_MAX_FILES, 2
fk = Fake(); r, text, q = go(fk)
check(not r["ok"] and fk.cleared() == ["f1", "f2"] and "3 more file(s) were not checked" in q[0][0]
      and text.count("NOT COMPLETE: 3 more file(s)") == 2, "over the limit: in the question and at the end")
with open(os.path.join(r["folder"], "shared-links.csv"), encoding="utf-8") as f:
    check("(3 more files),NOT CHECKED" in f.read(), "over the limit: in the record too")
fk = Fake(); fk.links = {k: [] for k in "abc"}; r, text, q = go(fk)
check(not r["ok"] and not q and "links to remove in the files that were checked" in text, "none found, but not all checked")
wf.SHARE_MAX_FILES = limit

names = [x["name"] for ts in c.TASKS.values() for x in ts]
check(len(names) == len(set(names)) == 263, "263 tasks, unique (%d)" % len(names))
print("\nFAILURES:", len(fails), fails or "")
sys.exit(1 if fails else 0)
