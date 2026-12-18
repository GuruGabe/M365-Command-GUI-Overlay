# test_folder_safety.py - folder_safety.py (shared by GAMGUI, M365GUI and
# Chromebook Toggle): which folders other people can change. Synthetic
# permissions first, then (Windows) real folders: a test folder in the temp
# folder given to Authenticated Users with icacls and then secured again.
# Only folders this test makes are changed.
import os, sys, shutil, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import folder_safety as fs

fails = []
def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)

# ---- rights and groups --------------------------------------------------------------
check(fs.rights_mask("0x1301bf") & fs.DELETE and fs.rights_mask("0x1301bf") & fs.FILE_WRITE_DATA,
      "Modify (0x1301bf) can write and delete")
check(fs.rights_mask("0x1200a9") & fs.CHANGE_MASK == 0, "Read & execute (0x1200a9) changes nothing")
check(fs.rights_mask("SDGXGWGR") & fs.GENERIC_WRITE and fs.rights_mask("GXGR") & fs.CHANGE_MASK == 0,
      "letters: GW / SD count, GX GR do not")
check(fs.rights_mask("FA") & fs.FILE_DELETE_CHILD and fs.rights_mask("LC") == fs.FILE_APPEND_DATA,
      "letters: FA includes delete-child; LC = add a subfolder")
check(fs.rights_mask("0xZZ") == 0 and fs.rights_mask("") == 0, "unreadable rights = 0")
check(fs.broad_group("AU") == "Authenticated Users" and fs.broad_group("S-1-1-0") == "Everyone"
      and fs.broad_group("S-1-5-21-1-2-3-513") == "Domain Users", "groups of other people")
check(fs.broad_group("BA") == "" and fs.broad_group("SY") == "" and fs.broad_group("CO") == ""
      and fs.broad_group("S-1-5-21-1-2-3-1252") == "" and fs.broad_group("S-1-5-21-1-2-3-512") == "",
      "not other people: Administrators, SYSTEM, CREATOR OWNER, one person, Domain Admins")

# ---- real SDDL seen on a Windows 11 PC (12-14-2026) -----------------------------------
GAM7 = ("O:BAD:(A;OICIID;FA;;;BA)(A;OICIID;FA;;;SY)(A;OICIID;0x1200a9;;;BU)"
        "(A;ID;0x1301bf;;;AU)(A;OICIIOID;SDGXGWGR;;;AU)")
GAM7_EXE = "O:BAD:(A;ID;FA;;;BA)(A;ID;FA;;;SY)(A;ID;0x1200a9;;;BU)(A;ID;0x1301bf;;;AU)"
PF = ("O:BAD:PAI(A;;FA;;;S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464)"
      "(A;;0x1301bf;;;SY)(A;OICIIO;GA;;;SY)(A;;0x1301bf;;;BA)(A;OICIIO;GA;;;BA)"
      "(A;;0x1200a9;;;BU)(A;OICIIO;GXGR;;;BU)(A;OICIIO;GA;;;CO)(A;;0x1200a9;;;AC)")
PF_APP = ("O:BAD:AI(A;ID;FA;;;SY)(A;OICIIOID;GA;;;SY)(A;ID;FA;;;BA)(A;OICIIOID;GA;;;BA)"
          "(A;ID;0x1200a9;;;BU)(A;OICIIOID;GXGR;;;BU)(A;OICIIOID;GA;;;CO)")
MINE = ("O:S-1-5-21-1-2-3-1252D:(A;OICIID;FA;;;SY)(A;OICIID;FA;;;BA)"
        "(A;OICIID;FA;;;S-1-5-21-1-2-3-1252)")
check(fs.risky_groups(GAM7, fs.CHANGE_MASK) == ["Authenticated Users"], "C:\\GAM7: Authenticated Users")
check(fs.risky_groups(PF, fs.CHANGE_MASK) == [] and fs.risky_groups(PF_APP, fs.CHANGE_MASK) == [],
      "Program Files: nobody else")
check(fs.risky_groups(MINE, fs.CHANGE_MASK) == [], "a folder in my own profile: nobody else")
check(fs.risky_groups("(A;;FA;;;AU)", fs.CHANGE_MASK) == [], "no D: part -> nothing read")
check(fs.risky_groups("D:(D;;FA;;;AU)(A;;0x1200a9;;;AU)", fs.CHANGE_MASK) == [],
      "deny entries and read-only entries are not findings")
check(fs.risky_groups("D:(A;OICIIO;GW;;;WD)", fs.ABOVE_MASK, include_inherit_only=False) == [],
      "a folder above: an entry only for what is inside does not count")
check(fs.risky_groups("D:(A;;LC;;;AU)", fs.ABOVE_MASK, include_inherit_only=False) == [],
      "the drive root's 'create folders' entry is not a rename right")

def fake(table):
    return lambda p: table.get(fs.key(p), "")
t = {fs.key("C:\\GAM7"): GAM7, fs.key("C:\\GAM7\\GAMGUI"): GAM7,
     fs.key("C:\\GAM7\\GAMGUI\\GAMGUI.exe"): GAM7_EXE}
f = fs.check("GAMGUI", "C:\\GAM7\\GAMGUI", "C:\\GAM7\\GAMGUI\\GAMGUI.exe", read=fake(t))
check(f and f["groups"] == ["Authenticated Users"] and f["where"] == "C:\\GAM7\\GAMGUI"
      and f["secure"] == "C:\\GAM7", "C:\\GAM7\\GAMGUI: found, and C:\\GAM7 is the folder to secure")
# the app folder secured, but C:\GAM7 above it can still be renamed
t2 = dict(t); t2[fs.key("C:\\GAM7\\GAMGUI")] = PF_APP; t2[fs.key("C:\\GAM7\\GAMGUI\\GAMGUI.exe")] = PF_APP
f2 = fs.check("GAMGUI", "C:\\GAM7\\GAMGUI", "C:\\GAM7\\GAMGUI\\GAMGUI.exe", read=fake(t2))
check(f2 and f2["where"] == "C:\\GAM7" and f2["secure"] == "C:\\GAM7",
      "only the app folder secured: C:\\GAM7 above it can still be renamed -> still a finding")
t3 = {fs.key("C:\\Program Files"): PF, fs.key("C:\\Program Files\\GAMGUI"): PF_APP,
      fs.key("C:\\Program Files\\GAMGUI\\GAMGUI.exe"): PF_APP}
check(fs.check("GAMGUI", "C:\\Program Files\\GAMGUI", "C:\\Program Files\\GAMGUI\\GAMGUI.exe",
               read=fake(t3)) is None, "Program Files\\GAMGUI: no finding")
check(fs.check("GAMGUI", "C:\\nowhere", read=fake({})) is None, "unreadable -> no finding")
check(fs.check("GAMGUI", "C:\\x", read=lambda p: 1 / 0) is None, "an error -> no finding, no crash")
t4 = {fs.key("C:\\Tools"): MINE, fs.key("C:\\Tools\\App.exe"): GAM7_EXE}
f4 = fs.check("App", "C:\\Tools", "C:\\Tools\\App.exe", read=fake(t4))
check(f4 and f4["where"] == "C:\\Tools\\App.exe" and f4["secure"] == "C:\\Tools",
      "only the program file is open to others: found, secure its folder")
check(fs._parents("C:\\A\\B\\C") == ["C:\\A\\B", "C:\\A"] and fs._parents("C:\\A") == []
      and fs._parents("\\\\srv\\share\\G\\App") == ["\\\\srv\\share\\G"],
      "folders above: never the drive or share root")

# ---- the fix text ---------------------------------------------------------------------
cmds = fs.secure_commands("C:\\GAM7")
check(cmds == ['icacls "C:\\GAM7" /setowner *S-1-5-32-544 /T /C',
               'icacls "C:\\GAM7" /inheritance:r',
               'icacls "C:\\GAM7" /remove:g *S-1-1-0 *S-1-5-11 *S-1-5-4 *S-1-5-7 *S-1-5-32-546 '
               '*S-1-5-2 *S-1-5-32-547',
               'icacls "C:\\GAM7" /grant:r *S-1-5-18:(OI)(CI)F *S-1-5-32-544:(OI)(CI)F '
               '*S-1-5-32-545:(OI)(CI)RX',
               'icacls "C:\\GAM7\\*" /reset /T /C'], "secure commands (SIDs, quoted)")
check(fs.secure_commands("C:\\X", ["S-1-5-21-1-2-3-513"])[2].endswith(" *S-1-5-21-1-2-3-513"),
      "secure commands: a Domain Users group found is removed too")
check(f["sids"] == ["S-1-5-11"], "the finding keeps the exact SIDs")
rs = fs.risky_sids("D:(A;;FA;;;DU)(A;;FA;;;S-1-5-21-9-9-9-513)(A;;FA;;;BU)", fs.CHANGE_MASK)
check(rs[-1] == "S-1-5-21-9-9-9-513" and "S-1-5-32-545" not in rs and len(rs) in (1, 2),
      "SIDs: DU resolved by Windows (or left out); Users is regranted, not removed")
txt = fs.fix_text("GAMGUI", [f], {"GAMGUI": "Install GAMGUI with GAMGUI-x-Setup.exe."},
                  "GAMGUI keeps its settings in %LOCALAPPDATA%\\GAMGUI instead.",
                  notes={"GAMGUI": "A NOTE FOR GAMGUI"}, closing="CHECK AGAIN HERE")
check("A NOTE FOR GAMGUI" in txt and txt.rstrip().endswith("CHECK AGAIN HERE"),
      "fix text: per-folder note and the app's closing line")
g = dict(f, label="GAM")
gt = fs.fix_text("GAMGUI", [g], {"GAMGUI": "x"}, notes={"GAM": "NO SAFE INSTALL YET"})
check("Recommended" not in gt and "NO SAFE INSTALL YET" in gt and "  1. Or keep it" in gt,
      "fix text: no install advice for a label without one -> the commands are way 1")
check("Recommended: Install GAMGUI" in txt and cmds[0] in txt and "C:\\GAM7" in txt
      and "Authenticated Users" in txt and "AFTER SECURING" in txt
      and all(ord(ch) < 128 for ch in txt), "fix text: why, what, both ways, ASCII")
check(fs.key("C:\\GAM7\\") == fs.key("c:/gam7"), "remembered folders ignore case and slashes")
gamf = dict(f, label="GAM", program="C:\\GAM7\\gam.exe", folder="C:\\GAM7", secure="C:\\GAM7")
both = fs.fix_text("GAMGUI", [gamf, f], {})
check(both.count("/setowner") == 1 and "securing C:\\GAM7 (above, for GAM) covers it too" in both,
      "two programs, one folder to secure: the commands appear once")
check(fs.all_commands([gamf, f]).count("/setowner") == 1
      and fs.all_commands([gamf, f]).split("\r\n")[0] == cmds[0], "copy: each folder's commands once")
other = dict(f, secure="C:\\GAM7x")
check(fs.all_commands([gamf, other]).count("/setowner") == 2, "C:\\GAM7x is not inside C:\\GAM7")
if os.name == "nt":
    du = fs.full_sid("DU")
    check(du == "" or (du.startswith("S-1-5-21-") and du.endswith("-513")),
          "DU -> this computer's Domain Users SID (%s)" % (du or "not on a domain"))

# ---- real folders (Windows) -----------------------------------------------------------
if os.name == "nt":
    import getpass
    # In the profile folder (only this account can change it): the temp
    # folder is not always there (e.g. C:\Temp gives Authenticated Users
    # write access - itself a correct finding).
    root = tempfile.mkdtemp(prefix="gamgui_fs_", dir=os.path.expanduser("~"))
    app = os.path.join(root, "Outer", "App")
    os.makedirs(app)
    exe = os.path.join(app, "App.exe")
    open(exe, "w").close()
    check(fs.check("App", app, exe) is None, "real: a new folder in my profile is safe")
    icacls = os.path.join(os.environ["SystemRoot"], "System32", "icacls.exe")
    outer = os.path.join(root, "Outer")
    r = subprocess.run([icacls, outer, "/grant", "*S-1-5-11:(OI)(CI)M"], capture_output=True, text=True)
    check(r.returncode == 0, "real: icacls gave Authenticated Users Modify on Outer")
    rf = fs.check("App", app, exe)
    check(rf and "Authenticated Users" in rf["groups"] and fs.key(rf["secure"]) == fs.key(outer),
          "real: found, and Outer is the folder to secure")
    # Secure it the way the fix text says - but with ME instead of
    # Administrators (this test is not elevated: no /setowner, and I must
    # still be able to delete the test folder).
    me = os.environ.get("USERDOMAIN", "") + "\\" + getpass.getuser()
    import shlex
    rcs = []
    for line in fs.secure_commands(outer, rf["sids"])[1:]:        # not /setowner (needs admin)
        argv = [icacls] + [a.replace("*S-1-5-32-544:", me + ":") for a in shlex.split(line, posix=False)[1:]]
        argv = [a[1:-1] if a.startswith('"') and a.endswith('"') else a for a in argv]
        rcs.append(subprocess.run(argv, capture_output=True, text=True).returncode)
    check(rcs == [0, 0, 0, 0], "real: secured with the fix's commands (me for Admins): %s" % rcs)
    check(fs.check("App", app, exe) is None, "real: no finding after securing")
    subprocess.run([icacls, root, "/reset", "/T", "/C", "/Q"], capture_output=True)
    shutil.rmtree(root, ignore_errors=True)
    check(not os.path.exists(root), "real: test folder removed")
    pf = os.environ.get("ProgramFiles", "C:\\Program Files")
    check(fs.check("Windows", os.path.join(pf, "Common Files")) is None,
          "real: Program Files\\Common Files is safe")
print("FAILURES: %d" % len(fails))
