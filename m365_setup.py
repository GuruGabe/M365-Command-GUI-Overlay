# =============================================================================
# m365_setup.py - the facts behind M365GUI's "Set up the CLI" window (v0.12;
# Gabe 10-27-2026: "install the M365 CLI and be able to initiate M365 login
# ... just a pop-up window if needed"). The same idea as GAMGUI's Set up GAM.
#
#   step     what is needed                    how M365GUI does it
#   -------  --------------------------------  -----------------------------------
#   1 node   Node.js (the CLI runs on it)      Windows: 'winget install --id
#                                              OpenJS.NodeJS.LTS' in its own
#                                              window (winget shows the license
#                                              and asks for admin approval);
#                                              macOS / Linux: nodejs.org
#   2 cli    the CLI for Microsoft 365         npm install -g @pnp/cli-microsoft365
#                                              (output shown in the window)
#   3 app    the CLI's own Entra app           'm365 setup' in its own window (a
#            (CLI v11: "appId is required.     wizard: create an app registration
#            TIP: use the "m365 setup"         - a Global admin consents - or use
#            command")                         an existing one)
#   4 login  a signed-in account               'm365 login --authType browser |
#                                              deviceCode' in its own window
#
# Pure functions - M365GUI.py does the asking and launching.
# =============================================================================

import os
import re
import shlex
import shutil

NPM_PACKAGE = "@pnp/cli-microsoft365"
NODE_DOWNLOAD_URL = "https://nodejs.org/en/download"
WINGET_NODE_ID = "OpenJS.NodeJS.LTS"           # winget search, checked 10-27-2026
# The CLI keeps its app ID in its 'clientId' setting (cli.js getClientId) or
# reads this environment variable.
APP_ID_ENV = "CLIMICROSOFT365_ENTRAAPPID"
CLIENT_ID_COMMAND = ["cli", "config", "get", "--key", "clientId", "--output", "json"]
SETUP_COMMAND = ["setup"]
_GUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")

# A failed command that the window can fix (the CLI's own texts, v11.11:
# Command.js "Log in to Microsoft 365 first", login.js "appId is required",
# and Entra's sign-in errors: expired / revoked token, MFA or consent needed).
_SETUP_ERRORS = re.compile(
    r"Log in to Microsoft 365 first|appId is required|"
    r"AADSTS(50173|700082|70043|70008|50076|50079|65001|500011)\b|"
    r"interaction_required|invalid_grant", re.I)


def find_npm(node_path, which=None):
    # npm, which comes with Node.js: next to node, else on the PATH. 0.18:
    # npm.exe too - nvm's stand-ins on Windows have npm.exe and no npm.cmd
    # (seen 11-10-2026).
    which = which or shutil.which
    folder = os.path.dirname(node_path or "")
    for name in (("npm.cmd", "npm.exe") if os.name == "nt" else ("npm",)):
        if folder and os.path.isfile(os.path.join(folder, name)):
            return os.path.join(folder, name)
    return which("npm") or ""


_CLI_PACKAGE_JSON = os.path.join("node_modules", "@pnp", "cli-microsoft365", "package.json")


def cli_prefix(m365_path):
    # 0.18: the npm prefix the CLI M365GUI uses was installed into, so
    # Update the CLI replaces THAT copy. With nvm, 'npm install -g' goes into
    # the active Node version's own folder (seen 11-10-2026) - a second m365
    # would appear while the old one stays first on the PATH. npm's layout:
    # Windows <prefix>\m365.cmd + <prefix>\node_modules; macOS / Linux
    # <prefix>/bin/m365 + <prefix>/lib/node_modules. "" = not known (npm's
    # own default is used, as before).
    if not m365_path:
        return ""
    folder = os.path.dirname(os.path.abspath(m365_path))
    if os.path.isfile(os.path.join(folder, _CLI_PACKAGE_JSON)):
        return folder
    parent = os.path.dirname(folder)
    if os.path.basename(folder) == "bin" and \
            os.path.isfile(os.path.join(parent, "lib", _CLI_PACKAGE_JSON)):
        return parent
    return ""


def npm_install_command(npm, m365_path=""):
    prefix = cli_prefix(m365_path)
    return [npm, "install", "-g"] + (["--prefix", prefix] if prefix else []) + [NPM_PACKAGE]


def node_install_plan(system, which=None):
    # ("winget", argv) on Windows with winget; ("download", url) otherwise.
    which = which or shutil.which
    if system == "Windows":
        winget = which("winget")
        if winget:
            # No --accept-...-agreements: winget shows Node.js's license in its
            # window and the person accepts it there.
            return "winget", [winget, "install", "--id", WINGET_NODE_ID, "--exact",
                              "--source", "winget"]
    return "download", NODE_DOWNLOAD_URL


def app_id_set(returncode, output, environ=None):
    # True when the CLI has an app ID: its clientId setting (a GUID) or the
    # environment variable.
    environ = os.environ if environ is None else environ
    if _GUID.search(environ.get(APP_ID_ENV) or ""):
        return True
    return returncode == 0 and bool(_GUID.search(output or ""))


def signed_in(account_line):
    # From M365GUI.account_text: "Signed in as: <who>" when signed in; every
    # other answer is "(...)" or "nobody - run 'm365 login'".
    who = (account_line or "").split("Signed in as:", 1)[-1].strip()
    return bool(who) and not who.startswith(("(", "nobody"))


# v0.17 (11-06-2026): a Node.js version manager's stand-in node.exe with no
# version chosen in it. Seen on Windows with nvm: 'node --version' exits 1,
# prints nothing on stdout and this on stderr, and the CLI cannot start
# either (its m365.cmd runs that same node). 0.16 showed "Installed:
# Node.js ?" and "Signed in as: (unknown - ...)" and offered no help.
NVM_NO_VERSION = "No active Node.js version is configured"
NODE_NOT_READY = ("nvm (a Node.js version manager) is installed, but no Node.js version "
                  "is chosen in it, so the CLI cannot start. In a terminal run: nvm install "
                  "<version>, then nvm use <version> (nvm's own advice) - or install Node.js.")


def node_not_ready(output):
    # True for that nvm answer - from node itself, or from m365 (which runs it).
    return NVM_NO_VERSION in (output or "")


def needs_window(account_line):
    # Open the window by itself at startup? Only for a clear problem: no
    # m365, no Node.js (or nvm with no version chosen), or nobody signed in.
    # "(could not check ...)" / "(unknown ...)" can be a network hiccup - not
    # a reason.
    line = account_line or ""
    return ("m365 not found" in line or "Node.js is not installed" in line
            or "Node.js is not ready" in line or "nobody" in line)


def needed_steps(node_found, cli_found, app_ok, account_line):
    steps = []
    if not node_found:
        steps.append("node")
    if not cli_found:
        steps.append("cli")
    if not app_ok:
        steps.append("app")
    if not signed_in(account_line):
        steps.append("login")
    return steps


# 0.19: what the CLI prints for a command it does not have (seen with CLI
# 12.0.0, 11-10-2026) - followed by its help screen, and exit code 0.
_UNKNOWN_COMMAND = re.compile(r"^Command '([^'\r\n]+)' was not found\.", re.M)


def unknown_command(output):
    # The command the CLI said it does not have, or "".
    found = _UNKNOWN_COMMAND.search(output or "")
    return found.group(1) if found else ""


def unknown_command_note(output):
    # The line M365GUI shows instead of treating that help screen as a result.
    name = unknown_command(output)
    if not name:
        return ""
    return ("[The CLI for Microsoft 365 on this computer does not have the command "
            "'m365 %s' - the task needs a newer CLI. Update it: Settings > Set up the "
            "CLI > Install / Update the CLI, then run the task again. Nothing was "
            "changed.]" % name)


# v0.31: with the CLI's normal settings it ASKS when a name fits more than one
# item ("Please choose one:") or an option is missing. Nobody can answer inside
# M365GUI; the CLI then ends (exit code 1) with "Warning: Detected unsettled
# top-level await". M365GUI shows the choices and this note instead of that.
_QUESTION = re.compile(r"^[^\w\"'{}\[\]]*(Please choose one:|Provide values for the following "
                       r"parameters:|Please specify one of the following options:|"
                       r"Multiple options for an option set specified\.)")
_COLORS = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")      # color and cursor codes
QUESTION_NOTE = ("[Nothing was changed: the CLI for Microsoft 365 asked a question, and M365GUI "
                 "cannot answer it. If it says 'Please choose one', several items have that "
                 "name: rename one of them, or use a task that takes the ID.]")


def output_lines(proc):
    # The lines a running command prints. After a question only its choices are
    # passed on, then the note.
    asked = hide = False
    for line in proc.stdout:
        plain = _COLORS.sub("", line)
        asked = asked or bool(_QUESTION.match(plain))
        if not asked:
            yield line
            continue
        hide = hide or ("navigate" in plain and "select" in plain) or "unsettled top-level" in plain
        if not hide:
            yield plain
    if asked:
        yield "\n" + QUESTION_NOTE + "\n"


def empty_note(argv, printed):
    # v0.32: a command that worked but printed nothing left only a blank line.
    # argv: the command; printed: did it print anything but blank lines?
    if printed:
        return ""
    words = []
    for word in argv:
        if str(word).startswith("-"):
            break
        words.append(word)
    if words and words[-1] in ("list", "get"):
        return "Nothing found - there is nothing to list."
    return "Done. The command worked; it had nothing to show."


def output_text(proc):
    # Everything a command prints, with the note FIRST (a CSV run shows only
    # the start of a failed row's output).
    text = "".join(output_lines(proc))
    if QUESTION_NOTE in text:
        text = QUESTION_NOTE + "\n" + text.replace("\n" + QUESTION_NOTE + "\n", "")
    return text


def setup_can_fix(output):
    # 0.26: not when the CLI itself is missing a part - signing in cannot fix that.
    return bool(_SETUP_ERRORS.search(output or "")) and not cli_part_missing(output)


# v0.26 (12-07-2026): CLI 12.1+ keeps its sign-in in Windows' protected storage
# through the OPTIONAL npm package @azure/msal-node-extensions (keytar inside). Its
# install step (node_modules\.bin\prebuild-install.cmd) is blocked by AppLocker /
# WDAC script rules when npm runs without administrator rights; npm then leaves the
# package out without an error, and every command fails with this - the CLI words it
# "Your login has expired", but signing in again cannot fix it. Seen live 12-07-2026.
_CLI_PART_MISSING = re.compile(r"Cannot find package '@azure/msal-node-extensions'")
CLI_REINSTALL_COMMAND = "npm install -g @pnp/cli-microsoft365"


def cli_part_missing(output):
    return bool(_CLI_PART_MISSING.search(output or ""))


def cli_part_missing_note(output):
    # The line shown after a failed task, or "".
    if not cli_part_missing(output):
        return ""
    return ("[The CLI for Microsoft 365 on this computer is missing a part it needs to "
            "keep your sign-in (@azure/msal-node-extensions), so signing in again will "
            "not help. npm leaves that part out without an error when its install step "
            "is blocked - for example by AppLocker script rules when npm ran without "
            "administrator rights. Fix: open a Command Prompt AS ADMINISTRATOR and run  "
            + CLI_REINSTALL_COMMAND + "  then sign in again. Nothing was changed.]")


# v0.32 (12-29-2026): messages seen live that do not say what to do. Checked in order.
_FAILURE_NOTES = (
    (r"Attempted to perform an unauthorized operation",
     "[You are not an admin of this SharePoint site. Being a SharePoint admin is not enough "
     "to look inside a site. Run 'Add a site collection admin' for this site with your own "
     "address, then run this task again. Afterwards 'Remove a site collection admin' takes "
     "you out again.]"),
    (r"does not include the expected permission",
     "[The CLI's sign-in does not have the permission Microsoft wants for this. In 'Search "
     "the audit log' that is normal for DLP records; the other kinds work.]"),
    (r"Verifing persistence failed",             # the CLI's own spelling
     "[Two CLI commands started at the same moment and got in each other's way. Run this "
     "one again.]"),
)


def failure_note(output):
    # What to do about a failed command, or "" when M365GUI does not know.
    note = cli_part_missing_note(output)
    for pattern, text in _FAILURE_NOTES:
        if not note and re.search(pattern, output or ""):
            note = text
    return note


def login_command(auth_type):
    if auth_type not in ("browser", "deviceCode"):
        raise ValueError("unknown sign-in type: " + str(auth_type))
    return ["login", "--authType", auth_type]


def _applescript_text(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def console_command(argv, title, system, which=None):
    # A NEW terminal window running argv and staying open afterwards, or None
    # when this system has no terminal M365GUI knows (same as GAMGUI 2.97).
    if system == "Windows":
        return ["cmd", "/c", "start", title, "cmd", "/k"] + list(argv)
    shell = " ".join(shlex.quote(a) for a in argv)
    shell += "; echo; read -r -p 'Press Enter to close this window...' _"
    if system == "Darwin":
        return ["osascript",
                "-e", 'tell application "Terminal" to do script %s' % _applescript_text(
                    "bash -c " + shlex.quote(shell)),
                "-e", 'tell application "Terminal" to activate']
    if system == "Linux":
        which = which or shutil.which
        for name, form in (("x-terminal-emulator", ["-e"]), ("gnome-terminal", ["--"]),
                           ("konsole", ["-e"]), ("xfce4-terminal", ["-x"]), ("xterm", ["-e"])):
            if which(name):
                return [name] + form + ["bash", "-c", shell]
    return None


def npm_failure_hint(output):
    # One line after a failed 'npm install -g'.
    text = output or ""
    if re.search(r"EACCES|permission denied|EPERM", text, re.I):
        return ("npm may not write to its global folder for this account. On macOS / "
                "Linux run this in Terminal:  sudo npm install -g " + NPM_PACKAGE
                + "  - or set up npm for your own account (npm docs: 'Resolving "
                "EACCES permissions errors').")
    if re.search(r"ENOTFOUND|ETIMEDOUT|ECONNRESET|network", text, re.I):
        return "npm could not reach the internet (registry.npmjs.org) - check the network or proxy."
    return ""
