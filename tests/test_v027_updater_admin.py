# test_v027_updater_admin.py - (12-10-2026) SECURITY: the Windows updater
# (updatem365gui.ps1) is started WITH ADMINISTRATOR RIGHTS when the installed (Program
# Files) copy updates itself. It must never start, or write its log into, a
# portable copy's folder: C:\ and C:\GAM7 let any signed-in user create or
# replace files there, so a planted M365GUI.exe would have run as administrator.
# The PowerShell part runs the updater's real Get-LaunchPath function and
# log-folder block against fake folders (nothing is downloaded or installed).
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
fails = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


src = open(os.path.join(ROOT, "updatem365gui.ps1"), encoding="utf-8").read()
main = open(os.path.join(ROOT, "M365GUI.py"), encoding="utf-8").read()

# ---- the script text ---------------------------------------------------------------
func = re.search(r"^function Get-LaunchPath \{.*?^\}\r?$", src, re.M | re.S)
check(func is not None, "Get-LaunchPath exists")
logblock = re.search(r'^if \(\$InstallType -eq "zip"\) \{.*?^\}\r?$', src, re.M | re.S)
check(logblock is not None, "the log folder depends on -InstallType")
check('$LogDir       = Join-Path $InstallRoot "Logs"' not in src,
      "the log no longer always goes into -InstallRoot")
check("Start-Process -FilePath $ExePath" not in src,
      "the portable exe is never started directly")
check(src.count("Get-LaunchPath -ExeInfo") == 2, "step 4 and the failure path both use Get-LaunchPath")
check(re.search(r"if \(\$InstallType -eq \"exe\"\) \{ return \$installed \}", src) is not None,
      "an -InstallType exe run only ever starts the installed copy")
if "M365GUI" == "GAMGUI":
    hashfn = re.search(r"^function Confirm-Hash \{.*?^\}\r?$", src, re.M | re.S).group(0)
    check("skipping hash check" not in hashfn and "throw" in hashfn.split("if (-not $Expected)")[1].split("}")[0],
          "no published SHA-256 = nothing installed")
check('os.path.join(LOG_DIR, "M365GUI-Update.log"' in main,
      "the 'update did not finish' message points at LOG_DIR")
check(not any(ord(c) > 127 for c in src), "the updater is ASCII only")

# ---- run the real function in PowerShell -------------------------------------------
HARNESS = r'''
$ErrorActionPreference = "Stop"
$fails = 0
function Check([string]$label, $got, $want) {
    if ("$got" -eq "$want") { Write-Output ("PASS " + $label) }
    else { Write-Output ("FAIL " + $label + " | got [" + $got + "] want [" + $want + "]"); $script:fails++ }
}
$root = $env:APP_LAUNCH_TEST_ROOT
$portable = Join-Path $root "portable"
$installedDir = Join-Path $root "Program Files\M365GUI"
New-Item -ItemType Directory -Path $portable, $installedDir -Force | Out-Null
$ExePath = Join-Path $portable "M365GUI.exe"
$installedExe = Join-Path $installedDir "M365GUI.exe"
Set-Content -LiteralPath $installedExe -Value "x"
$exeInfo = @{ Present = $true; Version = "1.0"; InstallLocation = $installedDir }
$noExe = @{ Present = $false; Version = ""; InstallLocation = "" }
FUNC
$script:IsAdmin = $false
function Test-IsAdmin { return $script:IsAdmin }
foreach ($case in @(
    @($true,  "exe",  "exe",  $true,  "INSTALLED"),
    @($true,  "auto", "exe",  $true,  "INSTALLED"),
    @($true,  "both", "exe",  $true,  "INSTALLED"),
    @($true,  "zip",  "exe",  $true,  "INSTALLED"),
    @($true,  "zip",  "none", $true,  ""),
    @($true,  "auto", "none", $true,  ""),
    @($false, "exe",  "exe",  $true,  "INSTALLED"),
    @($false, "zip",  "exe",  $true,  "PORTABLE"),
    @($false, "auto", "exe",  $true,  "PORTABLE"),
    @($false, "auto", "exe",  $false, "INSTALLED"),
    @($false, "zip",  "none", $false, ""),
    @($false, "auto", "none", $true,  "PORTABLE")
)) {
    $script:IsAdmin = $case[0]
    $InstallType = $case[1]
    $info = if ($case[2] -eq "exe") { $exeInfo } else { $noExe }
    if ($case[3]) { Set-Content -LiteralPath $ExePath -Value "x" }
    elseif (Test-Path -LiteralPath $ExePath) { Remove-Item -LiteralPath $ExePath -Force }
    $want = switch ($case[4]) { "INSTALLED" { $installedExe } "PORTABLE" { $ExePath } default { "" } }
    Check ("launch admin=" + $case[0] + " type=" + $case[1] + " exe=" + $case[2] + " portable=" + $case[3]) (Get-LaunchPath -ExeInfo $info) $want
}
$script:IsAdmin = $true; $InstallType = "exe"
Remove-Item -LiteralPath $installedExe -Force
Check "launch: admin run, registered exe missing" (Get-LaunchPath -ExeInfo $exeInfo) ""
Check "launch: admin run, no exe info" (Get-LaunchPath -ExeInfo $null) ""
$InstallRoot = $portable
foreach ($t in @("zip", "exe", "auto", "both")) {
    $InstallType = $t
    LOGBLOCK
    $want = if ($t -eq "zip") { Join-Path $portable "Logs" } else { Join-Path $env:LOCALAPPDATA "M365GUI\Logs" }
    Check ("log folder for -InstallType " + $t) $LogDir $want
}
Write-Output ("PSFAILURES: " + $fails)
'''
if os.name == "nt" and func and logblock:
    tmp = tempfile.mkdtemp(prefix="updtest-")
    try:
        script = os.path.join(tmp, "harness.ps1")
        text = HARNESS.replace("FUNC", func.group(0)).replace("LOGBLOCK", logblock.group(0))
        with open(script, "w", encoding="utf-8", newline="\r\n") as handle:
            handle.write(text)
        env = dict(os.environ, APP_LAUNCH_TEST_ROOT=os.path.join(tmp, "fake"))
        ran = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File", script],
                             capture_output=True, text=True, env=env, timeout=120)
        lines = ran.stdout.splitlines()
        for line in lines:
            if line.startswith(("PASS ", "FAIL ")):
                check(line.startswith("PASS "), "PowerShell: " + line[5:])
        check(any(l.strip() == "PSFAILURES: 0" for l in lines) and len(lines) >= 18,
              "PowerShell harness ran all cases (%d lines; stderr: %s)" % (len(lines), ran.stderr.strip()[:300]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
else:
    print("SKIP PowerShell part (not Windows, or Get-LaunchPath is missing)")

print("FAILURES: %d" % len(fails))
sys.exit(1 if fails else 0)
