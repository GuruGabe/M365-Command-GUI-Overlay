# =============================================================================
# Script:   M365GUI.py
# Author:   Gabriel Clifton (built with Claude)
# Created:  08-07-2026
# Modified: 11-02-2026
# Version:  0.16
#
# Purpose:
#   A graphical front-end for the CLI for Microsoft 365 (the "m365" command) -
#   the Microsoft-world counterpart to GAMGUI. Pick a task, fill in a form, see
#   the exact m365 command, run it, read the output.
#
#   CLI for Microsoft 365: https://pnp.github.io/cli-microsoft365/
#
# Command accuracy:
#   Every command in the catalog below was verified against a real m365 v11
#   install with `m365 <command> --help`. Options change between CLI versions;
#   if a command is rejected, check `m365 <command> --help`.
#
# Requirements:
#   - Python 3.10+ with tkinter (standard library only)
#   - CLI for Microsoft 365 installed and signed in:
#       npm i -g @pnp/cli-microsoft365   then   m365 login
# =============================================================================

import os
import sys
import shutil
import subprocess
import threading
import queue
import re
import json
import csv
import datetime
import configparser
import hashlib                 # SHA-256 check of update downloads
import tempfile
import webbrowser
import urllib.request          # the update check (GitHub's public release API)
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext, simpledialog

import platform

import m365_update             # macOS / Linux updater + What's new (from GAMGUI)
import m365_setup              # v0.12: the "Set up the CLI" window's facts
import folder_safety           # v0.29: folders other people can change (shared
                               # with GAMGUI and Chromebook Toggle)

APP_NAME = "M365GUI"
APP_VERSION = "0.32"

# GitHub repo that publishes M365GUI releases, and the API endpoint used by
# the built-in update check. The check only READS this public endpoint.
UPDATE_REPO = "GuruGabe/M365-Command-GUI-Overlay"
UPDATE_API_URL = "https://api.github.com/repos/" + UPDATE_REPO + "/releases/latest"
UPDATE_RELEASES_URL = "https://github.com/" + UPDATE_REPO + "/releases/latest"
# v0.30: the manual - the GitHub wiki, and the same text as one PDF
# (Help > Manual / Manual as PDF, and the browser version's Manual link).
MANUAL_URL = "https://github.com/" + UPDATE_REPO + "/wiki"
MANUAL_PDF_URL = MANUAL_URL + "/" + APP_NAME + "-Manual.pdf"

# =============================================================================
# SECTION: Locating the m365 CLI and M365GUI's own folders
# =============================================================================

def app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

def resource_path(name):
    # A file shipped INSIDE the built app (PyInstaller --add-data puts it in
    # sys._MEIPASS, e.g. CHANGELOG.txt for What's new), or next to
    # M365GUI.py when running from source.
    return os.path.join(getattr(sys, "_MEIPASS", None) or app_dir(), name)

def common_m365_locations():
    # Where npm puts the 'm365' command. A Mac app opened from Finder or the
    # Dock does NOT get the Terminal's PATH, so 'm365' can work in Terminal
    # yet be invisible here - these are checked after the PATH.
    home = os.path.expanduser("~")
    if os.name == "nt":
        return [os.path.join(os.environ.get("APPDATA") or "", "npm", "m365.cmd")]
    return ["/usr/local/bin/m365", "/opt/homebrew/bin/m365", "/usr/bin/m365",
            os.path.join(home, ".npm-global", "bin", "m365"),
            os.path.join(home, ".local", "bin", "m365")]

def find_m365(saved_path):
    # The CLI installs (via npm) as wrapper scripts. Prefer m365.cmd on Windows
    # (simplest to launch); npm also creates m365.ps1 (nvm setups) and an
    # extensionless script.
    if saved_path and os.path.isfile(saved_path):
        return saved_path
    for name in ("m365.cmd", "m365.exe", "m365.ps1", "m365"):
        candidate = os.path.join(app_dir(), name)
        if os.path.isfile(candidate):
            return candidate
    for name in ("m365.cmd", "m365.exe", "m365.ps1", "m365"):
        hit = shutil.which(name)
        if hit:
            return hit
    for candidate in common_m365_locations():
        if os.path.isfile(candidate):
            return candidate
    return ""

def find_node(near=""):
    # Node.js, which runs the CLI: next to the m365 wrapper (some npm
    # installs), on the PATH, then where its installers put it (a Mac app
    # started from Finder has no Terminal PATH).
    names = ("node.exe",) if os.name == "nt" else ("node",)
    for name in names:
        if near and os.path.isfile(os.path.join(near, name)):
            return os.path.join(near, name)
    hit = shutil.which("node")
    if hit:
        return hit
    if os.name == "nt":
        candidates = [os.path.join(os.environ.get("ProgramFiles") or r"C:\Program Files",
                                   "nodejs", "node.exe")]
    else:
        candidates = ["/usr/local/bin/node", "/opt/homebrew/bin/node", "/usr/bin/node"]
    return next((c for c in candidates if os.path.isfile(c)), "")

def _is_writable(path):
    # True only if a file can really be CREATED in 'path'. os.access(W_OK)
    # is unreliable on Windows (it reports Program Files as writable).
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".m365gui_write_test")
        with open(probe, "w") as handle:
            handle.write("")
        os.remove(probe)
        return True
    except Exception:
        return False

def data_dir():
    # Where M365GUI keeps m365gui.ini and Logs (v0.5, same rules as GAMGUI):
    #   macOS app      ~/Library/Application Support/M365GUI (never inside
    #                  the signed .app - writing there breaks its signature,
    #                  and an update replaces the bundle)
    #   portable copy  next to the app, so everything travels together
    #   installed copy (Program Files / /opt - not writable for the user)
    #                  %LOCALAPPDATA%\M365GUI or ~/.local/share/M365GUI
    base = app_dir()
    if sys.platform == "darwin" and getattr(sys, "frozen", False):
        target = m365_update.mac_data_dir()
    elif _is_writable(base):
        return base
    elif os.name == "nt":
        target = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                              "M365GUI")
    else:
        target = os.path.join(os.environ.get("XDG_DATA_HOME")
                              or os.path.join(os.path.expanduser("~"), ".local", "share"),
                              "M365GUI")
    try:
        os.makedirs(target, exist_ok=True)
    except Exception:
        pass
    return target

def _same_path(a, b):
    # True if two paths are the same folder (ignoring case and a trailing
    # slash). Used to tell whether THIS copy is the Setup.exe install.
    if not a or not b:
        return False
    try:
        na = os.path.normcase(os.path.normpath(a)).rstrip("\\/")
        nb = os.path.normcase(os.path.normpath(b)).rstrip("\\/")
        return na == nb
    except Exception:
        return False

def registry_exe_install():
    # The Setup.exe install record installer\m365gui.iss writes to
    # HKLM\SOFTWARE\M365GUI (Version + InstallLocation): a dict or None.
    # Windows only; any failure means "no installed copy found".
    if sys.platform != "win32":
        return None
    try:
        import winreg
    except Exception:
        return None
    for subkey in (r"SOFTWARE\M365GUI", r"SOFTWARE\WOW6432Node\M365GUI"):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, subkey) as key:
                values = {}
                for name, field in (("InstallLocation", "location"), ("Version", "version")):
                    try:
                        values[field] = str(winreg.QueryValueEx(key, name)[0])
                    except OSError:
                        values[field] = ""
                if values["location"] or values["version"]:
                    return values
        except OSError:
            continue
    return None

# No console window flashing up for each command (the built app has none).
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

CLI_SCRIPT = os.path.join("node_modules", "@pnp", "cli-microsoft365", "dist", "index.js")
CMD_SPECIAL = set('&|<>^%!"\r\n')

def build_invocation(exe, argv):
    # The program list that runs one m365 command. v0.4: npm's m365.cmd /
    # m365.ps1 wrappers only start "node <npm>\node_modules\@pnp\
    # cli-microsoft365\dist\index.js <args>", so M365GUI starts that itself -
    # NO shell. Through cmd.exe, a value such as a folder named 'Q&A' was
    # split at the '&' and the rest RAN AS A COMMAND (checked 10-22-2026).
    # v0.5: on macOS / Linux npm's 'm365' is a LINK to that index.js (it
    # starts with '#!/usr/bin/env node', which fails in a Mac app started
    # from Finder - no Terminal PATH), so follow the link and start node
    # ourselves there too.
    argv = join_dash_values(argv)                    # v0.31
    folder = os.path.dirname(exe)
    script = os.path.join(folder, CLI_SCRIPT)
    real = os.path.realpath(exe)
    if not os.path.isfile(script) and real.replace("\\", "/").endswith(
            "/@pnp/cli-microsoft365/dist/index.js"):
        script = real
    if os.path.isfile(script):
        node = find_node(folder)
        if node:
            return [node, script] + list(argv)
    low = exe.lower()
    if os.name == "nt" and low.endswith((".cmd", ".bat")):
        # Fallback for an unusual install: cmd.exe, but never with a value
        # cmd.exe would treat as part of a command.
        bad = [a for a in argv if CMD_SPECIAL & set(a)]
        if bad:
            raise ValueError("This value cannot be passed safely through m365.cmd "
                             "(it contains one of & | < > ^ % ! \"): " + bad[0])
        return [os.environ.get("COMSPEC", "cmd.exe"), "/c", exe] + list(argv)
    if os.name == "nt" and low.endswith(".ps1"):
        return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-File", exe] + list(argv)
    return [exe] + list(argv)

DATA_DIR = data_dir()
INI_PATH = os.path.join(DATA_DIR, "m365gui.ini")
LOG_DIR = os.path.join(DATA_DIR, "Logs")
# Favorites and Recent tasks (v0.6) - their own small JSON file, as in GAMGUI
# (task names can hold characters the .ini reader treats specially).
TASKLISTS_PATH = os.path.join(DATA_DIR, "m365gui_tasklists.json")
# Records the guided workflows keep (v0.8): hand-off records, incident evidence.
RECORDS_DIR = os.path.join(DATA_DIR, "Records")
RECENT_MAX = 10

def save_results(path, text):
    # Writes a command's CSV / JSON output to the chosen file and returns the
    # line for the output window (never raises).
    try:
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
    except OSError as exc:
        return "Could not save the results to %s: %s\n" % (path, exc)
    rows = text.count("\n")
    return "Saved to %s (%d line%s).\n" % (path, rows, "" if rows == 1 else "s")

def account_text(m365_path, run):
    # The top bar's "Signed in as" text, from 'm365 status' (run(argv) ->
    # (returncode, output)). Never raises.
    if not m365_path:
        return "Signed in as: (m365 not found)"
    try:
        rc, out = run(["status", "--output", "json"])
    except Exception as exc:
        return "Signed in as: (could not check: %s)" % exc
    start = out.find("{")
    try:
        info = json.loads(out[start:]) if start >= 0 else {}
    except ValueError:
        info = {}
    who = info.get("connectedAs") if isinstance(info, dict) else None
    if who:
        return "Signed in as: " + who
    if m365_setup.cli_part_missing(out):
        # v0.26: the CLI is missing @azure/msal-node-extensions (see m365_setup).
        return ("Signed in as: (the CLI is missing a part it needs to sign in - reinstall "
                "it from a Command Prompt run as administrator: "
                + m365_setup.CLI_REINSTALL_COMMAND + ")")
    if "logged out" in out.lower() or "not logged" in out.lower():
        return "Signed in as: nobody - run 'm365 login'"
    if "timed out after" in out:
        # v0.17: 'm365 status' fetches a new token when the saved one has run
        # out. When it cannot do that silently it WAITS for a sign-in (a page
        # opens in the browser, or a code M365GUI cannot show) - every CLI 12
        # user once after updating (its sign-in moved to the OS credential
        # store). The check's time limit then ends it.
        return ("Signed in as: (no answer - the CLI may be waiting for you to sign in "
                "again: Settings > Set up the CLI)")
    if m365_setup.node_not_ready(out):
        # v0.17: nvm's stand-in node with no version chosen.
        return "Signed in as: (Node.js is not ready - no version chosen in nvm; m365 cannot run)"
    if "node" in out.lower() and ("not recognized" in out.lower() or "not found" in out.lower()):
        return "Signed in as: (Node.js is not installed - m365 cannot run)"
    return "Signed in as: (unknown - " + (" ".join(out.split())[:60] or "no answer") + ")"

# The task catalog and the guided workflows live in their own modules (v0.6,
# like GAMGUI). These names are re-exported here: the tests and older code
# use them as M365GUI.<name>.
from m365_catalog import (T, F, TRANSFER_ACCESS_REMOVE, TRANSFER_ACCESS_KEEP,
                          join_dash_values, split_command,                  # v0.31
                          TASKS, WORKFLOW_PLANS, quote_if_needed, build_command,
                          task_key, find_task, task_matches, picker_kind,
                          user_search_commands, people_choices, GROUP_LIST_COMMAND,
                          group_choices, SAVE_CHOICES, SAVE_FORMATS, saves_output,
                          with_output_format, dropdown_start, FORM_VALUE,
                          bulk_available, bulk_guess_column, bulk_plan, script_text,
                          redact_secrets, CONNECTION_LIST_COMMAND, connection_choices,
                          connection_use_command, changes_connection,
                          TEAM_LIST_COMMAND, team_choices)
from m365_workflows import (BAD_FOLDER_CHARS, parse_json, onedrive_paths,
                            default_transfer_folder, size_text, transfer_onedrive,
                            staff_handoff, compromised_response, COMPROMISED_NEXT_STEPS,
                            remove_all_guests, admin_roles, shared_links,
                            conditional_access, move_to_site, team_settings,
                            power_platform, remove_links, external_users)

def random_password(length=16):
    # A new password for a compromised account: letters, digits and symbols
    # (at least one of each kind, as Microsoft 365's password rules want),
    # from the 'secrets' module (made for passwords, not 'random').
    import secrets
    import string
    # No % or ^ (cmd.exe treats them specially, should m365 ever be started
    # through m365.cmd) and no quotes.
    kinds = [string.ascii_uppercase, string.ascii_lowercase, string.digits, "!@#$*-_=+?"]
    chars = [secrets.choice(k) for k in kinds]
    pool = "".join(kinds)
    chars += [secrets.choice(pool) for _ in range(length - len(chars))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)

# =============================================================================
# SECTION: Color themes (light / dark) - v0.12, the same as GAMGUI's
#
# Dark mode is a SOFT, low-contrast dark gray - not pure black on white. It
# is applied through ttk's "clam" theme, the one ttk theme that honors custom
# colors on Windows (the native "vista" theme ignores most of them), plus
# direct coloring of the classic Tk widgets (the command preview and output
# boxes, Pick... lists, pop-up windows), which do not follow ttk styles.
# =============================================================================
DARK_PALETTE = {
    "bg":            "#2b2b2b",   # window and frame background
    "fg":            "#e0e0e0",   # normal text: soft off-white, not pure white
    "entry_bg":      "#3c3f41",   # entries, dropdowns, tree, output background
    "select_bg":     "#4a6785",   # selection highlight: a muted blue
    "select_fg":     "#ffffff",   # text on a selection
    "button_bg":     "#3c3f41",   # button face
    "button_active": "#4a4f52",   # button face while hovered/pressed
    "disabled":      "#808080",   # disabled text
    "trough":        "#3c3f41",   # scrollbar / progress troughs
}
# Light mode restores the platform-native ttk theme, so these values only
# cover the root window and the classic Tk widgets.
LIGHT_PALETTE = {
    "bg":            "#f0f0f0",
    "fg":            "#000000",
    "entry_bg":      "#ffffff",
    "select_bg":     "#0a64c8",
    "select_fg":     "#ffffff",
    "button_bg":     "#f0f0f0",
    "button_active": "#e0e0e0",
    "disabled":      "#a0a0a0",
    "trough":        "#e0e0e0",
}

# =============================================================================
# SECTION: Main window
# =============================================================================

class M365Gui(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME + " " + APP_VERSION
                   + " - CLI for Microsoft 365 Front-End")
        self.geometry("1120x740")
        self.minsize(900, 600)

        self.config_parser = configparser.ConfigParser()
        self.config_parser.read(INI_PATH)
        saved = self.config_parser.get(APP_NAME.lower(), "m365_path", fallback="")
        self.m365_path = find_m365(saved)

        os.makedirs(LOG_DIR, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%m-%d-%Y_%H-%M-%S")
        self.log_path = os.path.join(LOG_DIR, "M365GUI_" + stamp + ".log")

        self.output_queue = queue.Queue()
        self.running_proc = None
        self.workflow_cancel = False
        self.field_vars = []
        self.current_task = None
        # v0.5 (as in GAMGUI): check GitHub for a newer M365GUI at startup,
        # and show What's new once after an update. Both can be switched off
        # in the Help menu (saved in m365gui.ini).
        self.check_updates = self._setting("check_updates", "true") == "true"
        self.show_whats_new = self._setting("show_whats_new", "true") == "true"
        # v0.29 (Gabe 12-10-2026, as GAMGUI 3.13): warn at startup when
        # M365GUI, the m365 CLI or Node.js runs from a folder other people
        # who sign in to this computer can change. Off for good: Help menu;
        # off for the folders found: folder_warning_ignore ('|'-separated
        # folder_safety.key values - a NEW folder warns again).
        self.folder_warning = self._setting("folder_warning", "true") != "false"
        try:
            ignored = self._setting("folder_warning_ignore", "")
        except (ValueError, configparser.Error):
            ignored = ""
        self.folder_ignore = [k for k in ignored.split("|") if k]
        # v0.19 (Gabe 11-11-2026, as GAMGUI 3.04): 'Install updates
        # automatically' - an update found at startup is installed with NO
        # question where that needs no administrator prompt
        # (m365_update.silent_update_blocker); everywhere else M365GUI asks.
        self.auto_install_updates = self._setting("auto_install_updates", "false") == "true"
        self._update_in_progress = False
        self.favorites, self.recent = self._load_tasklists()
        self._group_cache = None             # the Pick... group list, loaded once
        # v0.12: light (default) or dark, remembered in m365gui.ini. Keep the
        # platform's own ttk theme so light mode restores the native look.
        self.style = ttk.Style(self)
        self._default_theme = self.style.theme_use()
        self.dark_mode = self._setting("dark_mode", "false") == "true"

        self._build_layout()
        self._apply_theme()                  # paint light or dark on first show
        self._build_menu()
        self._populate_tree()
        self._preselect()
        self.after(100, self._poll_output)
        self.after(1500, self._startup_checks)
        self._refresh_account()
        if not self.m365_path:
            self._append_output(
                "NOTE: the 'm365' CLI was not found. Install it with\n"
                "    npm i -g @pnp/cli-microsoft365\n"
                "then sign in with 'm365 login', or click 'Locate m365...'.\n")

    # ---- how m365 is started (see build_invocation: node directly) ----------
    def _build_invocation(self, argv):
        return build_invocation(self.m365_path, argv)

    # ---- layout -------------------------------------------------------------
    def _build_layout(self):
        top = ttk.Frame(self, padding=4); top.pack(side="top", fill="x")
        self.path_label = ttk.Label(top, text="m365: " + (self.m365_path or "(not found)"))
        self.path_label.pack(side="left")
        ttk.Button(top, text="Locate m365...", command=self._locate).pack(side="right")
        # v0.6 (GAMGUI's "signs in as" line): which account m365 is signed in
        # as, checked in the background at startup. Click it to check again.
        self.account_label = ttk.Label(top, text="Signed in as: (checking...)",
                                       cursor="hand2")
        self.account_label.pack(side="right", padx=12)
        self.account_label.bind("<Button-1>", lambda _e: self._refresh_account())
        # v0.11 (GAMGUI's Section dropdown): every account the CLI is signed
        # in with is a saved connection; choosing one here runs 'm365
        # connection use' so every later command runs as that account.
        self._connections = []               # [(label, name, active)]
        self.connection_var = tk.StringVar()
        self.connection_box = ttk.Combobox(top, textvariable=self.connection_var,
                                           state="readonly", width=38)
        self.connection_box.pack(side="right")
        self.connection_box.bind("<<ComboboxSelected>>", lambda _e: self._switch_connection())
        ttk.Label(top, text="Connection:").pack(side="right", padx=(12, 4))

        main = ttk.PanedWindow(self, orient="horizontal"); main.pack(fill="both", expand=True)
        left = ttk.Frame(main)
        # Search box: every word typed must appear in the section, task name
        # or description (m365_catalog.task_matches). Esc clears it.
        search_row = ttk.Frame(left); search_row.pack(fill="x", pady=(0, 4))
        ttk.Label(search_row, text="Search:").pack(side="left")
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(search_row, textvariable=self.search_var)
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(4, 0))
        self.search_entry.bind("<Escape>", lambda _e: self.search_var.set(""))
        self.search_var.trace_add("write", lambda *_: self._populate_tree())
        self.tree = ttk.Treeview(left, show="tree", selectmode="browse")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        # Right-click (Ctrl-click on a Mac) a task: add to / remove from Favorites.
        for event in ("<Button-3>", "<Button-2>", "<Control-Button-1>"):
            self.tree.bind(event, self._tree_menu)
        main.add(left, weight=1)

        right = ttk.Frame(main, padding=6); main.add(right, weight=3)
        self.desc_label = ttk.Label(right, text="Select a task on the left.",
                                    wraplength=720, justify="left")
        self.desc_label.pack(anchor="w")
        self.form_frame = ttk.Frame(right); self.form_frame.pack(fill="x", pady=6)

        pv = ttk.Frame(right); pv.pack(fill="x")
        ttk.Label(pv, text="Command preview (editable):").pack(side="left")
        ttk.Button(pv, text="Build", command=self._preview).pack(side="right")
        ttk.Button(pv, text="Copy", command=self._copy).pack(side="right")
        ttk.Button(pv, text="Save as script...", command=self._save_script).pack(side="right", padx=4)
        self.preview_box = tk.Text(right, height=3, wrap="word"); self.preview_box.pack(fill="x", pady=4)

        rb = ttk.Frame(right); rb.pack(fill="x")
        self.run_button = ttk.Button(rb, text="Run", command=self._run); self.run_button.pack(side="left")
        ttk.Button(rb, text="Stop", command=self._stop).pack(side="left", padx=4)
        # v0.6: run the open task once per row of a CSV file (as GAMGUI).
        self.bulk_button = ttk.Button(rb, text="Run for each CSV row...", command=self._bulk_dialog)
        self.bulk_button.pack(side="left", padx=4)
        ttk.Button(rb, text="Clear output", command=lambda: self.output_box.delete("1.0", "end")).pack(side="right")
        self.output_box = scrolledtext.ScrolledText(right, height=18, wrap="word"); self.output_box.pack(fill="both", expand=True, pady=4)

    def _populate_tree(self):
        # (Re)draws the task list: Favorites and Recent at the top, then every
        # section. With search words, only matching tasks show, sections open.
        needle = self.search_var.get().strip() if hasattr(self, "search_var") else ""
        self.tree.delete(*self.tree.get_children(""))
        for title, keys in (("Favorites", self.favorites), ("Recent", self.recent)):
            found = [(k, find_task(k)) for k in keys]
            found = [(k, hit) for k, hit in found if hit and
                     task_matches(hit[0], TASKS[hit[0]][hit[1]], needle)]
            if found:
                parent = self.tree.insert("", "end", text=title, open=True)
                for _key, (category, index) in found:
                    self.tree.insert(parent, "end", text=TASKS[category][index]["name"],
                                     values=(category, index))
        for category, tasks in TASKS.items():
            shown = [(i, t) for i, t in enumerate(tasks) if task_matches(category, t, needle)]
            if not shown:
                continue
            parent = self.tree.insert("", "end", text=category, open=bool(needle))
            for index, task in shown:
                self.tree.insert(parent, "end", text=task["name"], values=(category, index))
        if not needle or task_matches("", {"name": "Custom command", "desc": "any m365 command"}, needle):
            self.tree.insert("", "end", text="Custom command", values=("__custom__", 0))

    # ---- Favorites and Recent (v0.6, as GAMGUI: m365gui_tasklists.json) -----
    def _load_tasklists(self):
        try:
            with open(TASKLISTS_PATH, encoding="utf-8") as handle:
                data = json.load(handle)
            favorites = [k for k in data.get("favorites", []) if isinstance(k, str)]
            recent = [k for k in data.get("recent", []) if isinstance(k, str)]
        except (OSError, ValueError, AttributeError):
            favorites, recent = [], []
        return favorites, recent[:RECENT_MAX]

    def _save_tasklists(self):
        try:
            with open(TASKLISTS_PATH, "w", encoding="utf-8") as handle:
                json.dump({"favorites": self.favorites, "recent": self.recent}, handle, indent=1)
        except OSError as exc:
            self._log("Could not save Favorites/Recent: " + str(exc))

    def _remember_recent(self):
        # The task just run moves to the top of Recent (at most RECENT_MAX).
        task = self.current_task
        if not task:
            return
        key = next((task_key(c, t["name"]) for c, ts in TASKS.items() for t in ts if t is task), None)
        if not key:
            return
        self.recent = [key] + [k for k in self.recent if k != key][:RECENT_MAX - 1]
        self._save_tasklists()
        self._refresh_special_nodes()

    def _refresh_special_nodes(self):
        # Redraws the list but keeps the selected task selected.
        selected = self.tree.selection()
        values = self.tree.item(selected[0], "values") if selected else None
        self._populate_tree()
        if values:
            for parent in self.tree.get_children(""):
                if self.tree.item(parent, "text") in ("Favorites", "Recent"):
                    continue
                for child in self.tree.get_children(parent):
                    if tuple(self.tree.item(child, "values")) == tuple(values):
                        self.tree.selection_set(child)
                        self.tree.see(child)
                        return

    def _tree_menu(self, event):
        item = self.tree.identify_row(event.y)
        if not item:
            return
        values = self.tree.item(item, "values")
        if not values or values[0] == "__custom__":
            return
        key = task_key(values[0], TASKS[values[0]][int(values[1])]["name"])
        menu = tk.Menu(self, tearoff=0)
        if key in self.favorites:
            menu.add_command(label="Remove from Favorites", command=lambda: self._toggle_favorite(key))
        else:
            menu.add_command(label="Add to Favorites", command=lambda: self._toggle_favorite(key))
        menu.tk_popup(event.x_root, event.y_root)

    def _toggle_favorite(self, key):
        if key in self.favorites:
            self.favorites.remove(key)
        else:
            self.favorites.append(key)
        self._save_tasklists()
        self._refresh_special_nodes()

    # ---- Staff hand-off / compromised account (v0.8), admin roles (v0.13) -------
    def _run_record_workflow(self, name):
        # The workflows that keep a record folder in RECORDS_DIR. They ask
        # their one question through _ask_yesno; the new password (compromised)
        # goes to _show_secret on the window's thread - never to the output.
        # admin_roles, shared_links and conditional_access (v0.14) only read, so
        # they ask nothing.
        self.workflow_cancel = False
        self.run_button.config(state="disabled")
        values = self._collect()

        def show_secret(title, secret):
            self.output_queue.put(lambda: self._show_secret(title, secret))
            self.output_queue.put("(The new password is in its own window - it is not "
                                  "shown here or saved in any log.)\n")

        def worker():
            try:
                os.makedirs(RECORDS_DIR, exist_ok=True)
                if name == "staff_handoff":
                    staff_handoff(self._capture, self.output_queue.put, self._ask_yesno,
                                  lambda: self.workflow_cancel, values, RECORDS_DIR)
                elif name == "move_to_site":      # v0.15: asks once before moving
                    move_to_site(self._capture, self.output_queue.put, self._ask_yesno,
                                 lambda: self.workflow_cancel, values, RECORDS_DIR)
                elif name == "remove_links":      # v0.31: asks once before removing
                    remove_links(self._capture, self.output_queue.put, self._ask_yesno,
                                 lambda: self.workflow_cancel, values, RECORDS_DIR)
                elif name == "admin_roles":
                    admin_roles(self._capture, self.output_queue.put,
                                lambda: self.workflow_cancel, values, RECORDS_DIR)
                elif name == "shared_links":
                    shared_links(self._capture, self.output_queue.put,
                                 lambda: self.workflow_cancel, values, RECORDS_DIR)
                elif name == "external_users":    # v0.32: read-only, asks nothing
                    external_users(self._capture, self.output_queue.put,
                                   lambda: self.workflow_cancel, values, RECORDS_DIR)
                elif name == "team_settings":     # v0.15: read-only, asks nothing
                    team_settings(self._capture, self.output_queue.put,
                                  lambda: self.workflow_cancel, values, RECORDS_DIR)
                elif name == "conditional_access":
                    conditional_access(self._capture, self.output_queue.put,
                                       lambda: self.workflow_cancel, values, RECORDS_DIR)
                elif name == "power_platform":    # v0.16: read-only, asks nothing
                    power_platform(self._capture, self.output_queue.put,
                                   lambda: self.workflow_cancel, values, RECORDS_DIR)
                else:
                    compromised_response(self._capture, self.output_queue.put, self._ask_yesno,
                                         lambda: self.workflow_cancel, values, RECORDS_DIR,
                                         show_secret, random_password)
            except Exception as exc:
                self.output_queue.put("WORKFLOW ERROR: " + str(exc) + "\n")
            finally:
                self.running_proc = None
                self.output_queue.put(None)
        threading.Thread(target=worker, daemon=True).start()

    def _show_secret(self, title, secret):
        # A small window with the secret in a read-only box and a Copy button.
        # Deliberately NOT _append_output: that writes to the session log.
        win = tk.Toplevel(self)
        win.title(APP_NAME + " - New password")
        win.transient(self)
        ttk.Label(win, text=title, padding=8, wraplength=460).pack(anchor="w")
        # The text goes straight into the box: a StringVar made here would be
        # garbage-collected when this method returns and the box would show
        # EMPTY (found by tests/test_v08_workflows.py) - a reset password
        # nobody ever saw.
        box = ttk.Entry(win, width=40, font=("Consolas", 12))
        box.insert(0, secret)
        box.configure(state="readonly")
        box.pack(padx=8, fill="x")
        row = ttk.Frame(win, padding=8); row.pack(fill="x")

        def copy():
            self.clipboard_clear()
            self.clipboard_append(secret)
        ttk.Button(row, text="Copy", command=copy).pack(side="left")
        ttk.Button(row, text="Close", command=win.destroy).pack(side="right")
        self._secret_window = win              # the tests reach the window through this

    # ---- Run for each CSV row (v0.6) ----------------------------------------
    def _bulk_dialog(self):
        # Choose a CSV file, say which column fills each box (or the form's
        # value), optionally only the first N rows, then run.
        task = self.current_task
        if not task or not bulk_available(task):
            messagebox.showinfo(APP_NAME, "Open an ordinary task first (not Custom command "
                                "or a guided workflow) - it then runs once per CSV row.")
            return
        if self.running_proc is not None:
            messagebox.showinfo(APP_NAME, "A command is already running.")
            return
        win = tk.Toplevel(self)
        win.title(APP_NAME + " - Run for each CSV row: " + task["name"])
        win.transient(self)
        frame = ttk.Frame(win, padding=8); frame.pack(fill="both", expand=True)
        path_var = tk.StringVar()
        ttk.Label(frame, text="CSV file (first row = column names):").grid(row=0, column=0, sticky="w")
        ttk.Entry(frame, textvariable=path_var, width=56).grid(row=0, column=1, sticky="we", padx=4)
        maps = {}
        state = {"headers": [], "rows": []}
        grid = ttk.Frame(frame); grid.grid(row=2, column=0, columnspan=3, sticky="we", pady=8)
        note = ttk.Label(frame, text="Choose a CSV file.", wraplength=620, justify="left")
        note.grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))

        def load(path):
            try:
                with open(path, encoding="utf-8-sig", newline="") as handle:
                    reader = csv.DictReader(handle)
                    state["rows"] = [r for r in reader]
                    state["headers"] = list(reader.fieldnames or [])
            except (OSError, csv.Error, UnicodeDecodeError) as exc:
                note.config(text="Could not read the file: " + str(exc))
                return
            for child in grid.winfo_children():
                child.destroy()
            maps.clear()
            choices = [FORM_VALUE] + state["headers"]
            for row, field in enumerate(task["fields"]):
                ttk.Label(grid, text=field["label"]).grid(row=row, column=0, sticky="w", pady=1)
                var = tk.StringVar(value=bulk_guess_column(field, state["headers"]))
                ttk.Combobox(grid, textvariable=var, values=choices, state="readonly",
                             width=34).grid(row=row, column=1, sticky="w", padx=6, pady=1)
                maps[field["key"]] = var
            note.config(text="%d data row(s), columns: %s" % (len(state["rows"]),
                                                              ", ".join(state["headers"])))

        def browse():
            path = filedialog.askopenfilename(parent=win, title="CSV file",
                                              filetypes=[("CSV file", "*.csv"), ("All files", "*.*")])
            if path:
                path_var.set(path)
                load(path)
        ttk.Button(frame, text="Browse...", command=browse).grid(row=0, column=2)
        limit_var = tk.StringVar()
        bottom = ttk.Frame(frame); bottom.grid(row=3, column=0, columnspan=3, sticky="we")
        ttk.Label(bottom, text="Test run - only the first").pack(side="left")
        ttk.Entry(bottom, textvariable=limit_var, width=5).pack(side="left", padx=4)
        ttk.Label(bottom, text="rows (blank = every row)").pack(side="left")

        def plan():
            if not state["rows"]:
                if path_var.get().strip():
                    load(path_var.get().strip())
                if not state["rows"]:
                    messagebox.showerror(APP_NAME, "Choose a CSV file with at least one data row.",
                                         parent=win)
                    return None
            limit = limit_var.get().strip()
            if limit and (not limit.isdigit() or int(limit) < 1):
                messagebox.showerror(APP_NAME, "Test rows must be a whole number of 1 or more.",
                                     parent=win)
                return None
            rows = state["rows"][:int(limit)] if limit else state["rows"]
            steps = bulk_plan(task, self.current_category, self._collect(),
                              {k: v.get() for k, v in maps.items()}, rows)
            bad = [(n, err) for n, _argv, err in steps if err]
            if bad:
                messagebox.showerror(APP_NAME, "%d row(s) cannot be run - fix the CSV (or the "
                                     "column choices) first:\n\n" % len(bad)
                                     + "\n".join("row %d: %s" % b for b in bad[:8]), parent=win)
                return None
            return steps

        def first():
            steps = plan()
            if steps:
                messagebox.showinfo(APP_NAME, "Row %d runs:\n\nm365 %s\n\n(%d row(s) in all)"
                                    % (steps[0][0], " ".join(quote_if_needed(a) for a in steps[0][1]),
                                       len(steps)), parent=win)

        def go():
            steps = plan()
            if not steps:
                return
            if task["destructive"] and not messagebox.askyesno(
                    APP_NAME + " - CONFIRM", "This makes a change or deletes data, once per "
                    "row - %d row(s).\n\nFirst row:\nm365 %s\n\n%sAre you sure?"
                    % (len(steps), " ".join(quote_if_needed(a) for a in steps[0][1]),
                       task["warning"] + "\n\n" if task.get("warning") else ""), parent=win):
                return
            win.destroy()
            self._run_bulk(task, steps, path_var.get().strip())
        buttons = ttk.Frame(frame); buttons.grid(row=4, column=0, columnspan=3, sticky="e", pady=(8, 0))
        ttk.Button(buttons, text="Show the first row's command", command=first).pack(side="left")
        ttk.Button(buttons, text="Run", command=go).pack(side="left", padx=4)
        ttk.Button(buttons, text="Cancel", command=win.destroy).pack(side="left")
        frame.columnconfigure(1, weight=1)
        self._bulk_window = win               # the tests reach the dialog through this

    def _run_bulk(self, task, steps, source):
        # One m365 command per row, in order, on a worker thread. Stop ends it
        # after the current row. A CSV record of every row goes to Logs.
        self.workflow_cancel = False
        self.run_button.config(state="disabled")
        self._remember_recent()
        stamp = datetime.datetime.now().strftime("%m-%d-%Y_%H-%M-%S")
        record = os.path.join(LOG_DIR, "Bulk_%s_%s.csv" % (re.sub(r"[^A-Za-z0-9]+", "-",
                                                                  task["name"]).strip("-"), stamp))

        def worker():
            done = failed = 0
            rows = [["csv row", "result", "command", "detail"]]
            try:
                self.output_queue.put("\n===== %s - once per row of %s (%d row(s)) =====\n"
                                      % (task["name"], source, len(steps)))
                for number, argv, _err in steps:
                    if self.workflow_cancel:
                        self.output_queue.put("[Stopped - the remaining rows were not run.]\n")
                        break
                    shown = "m365 " + " ".join(quote_if_needed(a) for a in argv)
                    rc, out = self._capture(argv)
                    detail = " ".join(out.split())[:200]
                    if rc == 0:
                        done += 1
                        self.output_queue.put("  row %d OK      %s\n" % (number, shown))
                    else:
                        failed += 1
                        self.output_queue.put("  row %d FAILED  %s\n          %s\n" % (number, shown, detail))
                    rows.append([number, "OK" if rc == 0 else "FAILED", redact_secrets(shown),
                                 redact_secrets(detail)])
                try:
                    os.makedirs(LOG_DIR, exist_ok=True)
                    with open(record, "w", newline="", encoding="utf-8") as handle:
                        csv.writer(handle).writerows(rows)
                    self.output_queue.put("Record of every row: %s\n" % record)
                except OSError as exc:
                    self.output_queue.put("Could not save the record: %s\n" % exc)
                self.output_queue.put("===== DONE: %d OK, %d failed =====\n" % (done, failed))
            except Exception as exc:
                self.output_queue.put("BULK RUN ERROR: " + str(exc) + "\n")
            finally:
                self.running_proc = None
                self.output_queue.put(None)
        threading.Thread(target=worker, daemon=True).start()

    # ---- Pick... lists (v0.6) -------------------------------------------------
    def _pick(self, kind, var):
        # A small window: type the start of a name or address, pick from the
        # list, OK fills the box. Users are searched on the server (thousands
        # in a tenant); groups are loaded once per session.
        if not self.m365_path:
            messagebox.showerror(APP_NAME, "m365 CLI not found. Install it or click Locate m365.")
            return
        win = tk.Toplevel(self)
        win.title(APP_NAME + " - Pick a " + kind)
        win.transient(self)
        win.geometry("560x420")
        row = ttk.Frame(win, padding=6); row.pack(fill="x")
        ttk.Label(row, text=("Name or address starts with:" if kind == "user"
                             else "Name or address contains:")).pack(side="left")
        text = tk.StringVar(value=var.get().strip())
        entry = ttk.Entry(row, textvariable=text); entry.pack(side="left", fill="x", expand=True, padx=4)
        status = ttk.Label(win, text="", padding=(6, 0)); status.pack(anchor="w")
        box = tk.Listbox(win, activestyle="dotbox"); box.pack(fill="both", expand=True, padx=6, pady=4)
        values = []
        loaded = {}                          # "connections": filled by load_connections

        def show(choices, note):
            if not win.winfo_exists():
                return
            box.delete(0, "end")
            values[:] = [value for _label, value in choices]
            for label, _value in choices:
                box.insert("end", label)
            status.config(text=note)

        def search(*_):
            if kind == "connection":
                # v0.11: the saved connections, read again each time (quick,
                # and a sign-in may have added one).
                if "connections" not in loaded:
                    return                  # still loading; shown when it arrives
                words = text.get().lower().split()
                found = [(label, name) for label, name, _a in loaded["connections"]
                         if all(w in (label + " " + name).lower() for w in words)]
                show(found, "%d connection(s)" % len(found))
                return
            if kind == "team":                # v0.31: the box gets the Team's ID
                if "teams" not in loaded:
                    return                  # still loading; shown when it arrives
                found = team_choices(loaded["teams"], text.get())
                show(found, "%d Team(s)" % len(found))
                return
            if kind == "group":
                if self._group_cache is None:
                    return                  # still loading; shown when it arrives
                found = group_choices(self._group_cache, text.get())
                show(found, "%d group(s)" % len(found))
                return
            commands = user_search_commands(text.get())
            if not commands:
                show([], "Type the start of a name or address, then press Enter.")
                return
            status.config(text="Searching...")

            def work():
                results = []
                for argv in commands:
                    rc, out = self._quiet_run(argv, timeout=120)
                    data = parse_json(out) if rc == 0 else None
                    if not isinstance(data, list):
                        note = "Could not search: " + " ".join(out.split())[:120]
                        self.output_queue.put(lambda: show([], note))
                        return
                    results.append(data)
                found = people_choices(results)
                self.output_queue.put(lambda: show(found, "%d user(s)" % len(found)))
            threading.Thread(target=work, daemon=True).start()

        def choose(*_):
            pick = box.curselection()
            if pick:
                var.set(values[pick[0]])
                win.destroy()

        buttons = ttk.Frame(win, padding=6); buttons.pack(fill="x")
        ttk.Button(buttons, text="OK", command=choose).pack(side="right")
        ttk.Button(buttons, text="Cancel", command=win.destroy).pack(side="right", padx=4)
        if kind == "user":
            ttk.Button(row, text="Search", command=search).pack(side="left")
            entry.bind("<Return>", search)
        else:
            text.trace_add("write", search)
        box.bind("<Double-Button-1>", choose)
        entry.focus_set()
        if kind == "group" and self._group_cache is None:
            status.config(text="Loading the groups (once per session)...")

            def load():
                rc, out = self._quiet_run(GROUP_LIST_COMMAND, timeout=300)
                data = parse_json(out) if rc == 0 else None
                if isinstance(data, list):
                    self._group_cache = data
                    self.output_queue.put(search)
                else:
                    note = "Could not load the groups: " + " ".join(out.split())[:120]
                    self.output_queue.put(lambda: show([], note))
            threading.Thread(target=load, daemon=True).start()
        elif kind == "connection":
            status.config(text="Loading the saved connections...")

            def load_connections():
                rc, out = self._quiet_run(CONNECTION_LIST_COMMAND)
                data = parse_json(out) if rc == 0 else None
                if isinstance(data, list):
                    loaded["connections"] = connection_choices(data)
                    self.output_queue.put(search)
                else:
                    note = "Could not list the connections: " + " ".join(out.split())[:120]
                    self.output_queue.put(lambda: show([], note))
            threading.Thread(target=load_connections, daemon=True).start()
        elif kind == "team":
            status.config(text="Loading the Teams...")

            def load_teams():
                rc, out = self._quiet_run(TEAM_LIST_COMMAND, timeout=300)
                data = parse_json(out) if rc == 0 else None
                if isinstance(data, list):
                    loaded["teams"] = data
                    self.output_queue.put(search)
                else:
                    note = "Could not load the Teams: " + " ".join(out.split())[:120]
                    self.output_queue.put(lambda: show([], note))
            threading.Thread(target=load_teams, daemon=True).start()
        else:
            search()

    # ---- "Signed in as" (v0.6) ----------------------------------------------
    def _refresh_account(self):
        self.account_label.config(text="Signed in as: (checking...)")
        threading.Thread(target=self._account_worker, daemon=True).start()

    def _account_worker(self):
        # OFF the UI thread: 'm365 status'. Never touches running_proc, so a
        # task can run at the same time.
        text = account_text(self.m365_path, self._quiet_run)
        self.output_queue.put(lambda: self.account_label.config(text=text))
        # v0.12: once per session, open Set up the CLI when there is a clear
        # problem (no m365, no Node.js, nobody signed in).
        if m365_setup.needs_window(text):
            self.output_queue.put(lambda: self._auto_open_setup(text))
        # v0.11: then the saved connections for the Connection list. A CLI
        # that cannot list them (not signed in, too old) leaves the list empty.
        choices = []
        if self.m365_path:
            rc, out = self._quiet_run(CONNECTION_LIST_COMMAND)
            choices = connection_choices(parse_json(out)) if rc == 0 else []
        self.output_queue.put(lambda: self._apply_connections(choices))

    # ---- Connection list (v0.11) ----------------------------------------------
    def _active_connection_label(self):
        return next((label for label, _name, active in self._connections if active), "")

    def _apply_connections(self, choices):
        self._connections = choices
        self.connection_box.config(values=[label for label, _name, _active in choices])
        self.connection_var.set(self._active_connection_label())

    def _switch_connection(self):
        # Run 'connection use' for the connection chosen in the list. Not
        # while a task or workflow runs: its next commands would suddenly run
        # as another account, in another tenant.
        chosen = self.connection_var.get()
        target = next((c for c in self._connections if c[0] == chosen), None)
        if target is None or target[2]:
            self.connection_var.set(self._active_connection_label())
            return
        if self.running_proc is not None or str(self.run_button.cget("state")) == "disabled":
            messagebox.showinfo(APP_NAME, "A task is running. Switch the connection when it "
                                          "has finished (or click Stop).")
            self.connection_var.set(self._active_connection_label())
            return
        label, name, _active = target
        self.account_label.config(text="Signed in as: (switching...)")

        def work():
            rc, out = self._quiet_run(connection_use_command(name))
            if rc == 0:
                self.output_queue.put("\nSwitched to the connection %s - every command now "
                                      "runs as that account.\n" % label)
                self.output_queue.put(lambda: self._after_task(["connection", "use"]))
            else:
                note = " ".join(out.split())[:200] or "no answer"
                self.output_queue.put("\nCould not switch to %s: %s\n" % (label, note))
                self.output_queue.put(self._refresh_account)
        threading.Thread(target=work, daemon=True).start()

    def _after_task(self, argv):
        # After signing in / out or changing a connection: the group list
        # cached for Pick... may belong to another tenant now, and "Signed
        # in as" and the Connection list must be read again.
        if changes_connection(argv):
            self._group_cache = None
            self._refresh_account()

    def _quiet_run(self, argv, timeout=60):
        # One m365 command for the window's own checks: (returncode, output).
        try:
            r = subprocess.run(self._build_invocation(argv), capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=timeout,
                               stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
            return r.returncode, (r.stdout or "") + (r.stderr or "")
        except Exception as exc:
            return 1, str(exc)

    def _preselect(self):
        for parent in self.tree.get_children(""):
            self.tree.item(parent, open=True)
            for child in self.tree.get_children(parent):
                if self.tree.item(child, "text") == "Create user":
                    self.tree.selection_set(child); self.tree.see(child)
                    self._on_select(None); return
            kids = self.tree.get_children(parent)
            if kids:
                self.tree.selection_set(kids[0]); self._on_select(None)
            return

    def _on_select(self, _e):
        item = self.tree.selection()
        if not item: return
        vals = self.tree.item(item[0], "values")
        if not vals: return
        if vals[0] == "__custom__": self._show_custom(); return
        task = TASKS[vals[0]][int(vals[1])]
        if task is self.current_task:
            # Already open (e.g. the list was redrawn after a run and the
            # same task re-selected): keep the boxes as they are - redrawing
            # the form would wipe what was typed.
            return
        self.current_category = vals[0]
        self.current_task = task
        self._show_form(self.current_task)

    def _clear_form(self):
        for c in self.form_frame.winfo_children(): c.destroy()
        self.field_vars = []

    def _show_form(self, task):
        self._clear_form()
        self.desc_label.config(text=task["name"] + ": " + task["desc"])
        for row, field in enumerate(task["fields"]):
            label = field["label"] + (" *" if field["required"] else "")
            ttk.Label(self.form_frame, text=label).grid(row=row, column=0, sticky="w", pady=2)
            var = tk.StringVar(value=field["default"])
            if field["choices"] is not None:
                w = ttk.Combobox(self.form_frame, textvariable=var, values=field["choices"], state="readonly", width=40)
                var.set(dropdown_start(field))   # v0.6: the default, not always the first
            else:
                w = ttk.Entry(self.form_frame, textvariable=var, width=62)
            w.grid(row=row, column=1, sticky="we", pady=2, padx=6)
            # v0.6: a Pick... list for boxes that take a user or a group.
            kind = picker_kind(getattr(self, "current_category", ""), task, field)
            if kind:
                ttk.Button(self.form_frame, text="Pick...",
                           command=lambda k=kind, v=var: self._pick(k, v)).grid(
                               row=row, column=2, sticky="w", pady=2)
            self.field_vars.append((field["key"], var))
        # v0.6 "Save results to": a list task can send its results to a CSV
        # or JSON file instead of the window (the CLI writes the format).
        self.save_var = tk.StringVar(value="Screen")
        self.save_path_var = tk.StringVar(value="")
        if saves_output(task):
            row = len(task["fields"])
            ttk.Label(self.form_frame, text="Save results to").grid(row=row, column=0, sticky="w", pady=2)
            line = ttk.Frame(self.form_frame)
            line.grid(row=row, column=1, sticky="we", pady=2, padx=6)
            ttk.Combobox(line, textvariable=self.save_var, values=SAVE_CHOICES, state="readonly",
                         width=12).pack(side="left")
            path_entry = ttk.Entry(line, textvariable=self.save_path_var)
            path_entry.pack(side="left", fill="x", expand=True, padx=4)
            browse = ttk.Button(self.form_frame, text="Browse...", command=self._browse_save)
            browse.grid(row=row, column=2, sticky="w", pady=2)

            def show_path(*_):
                state = "disabled" if self.save_var.get() == "Screen" else "normal"
                path_entry.configure(state=state)
                browse.configure(state=state)
            self.save_var.trace_add("write", show_path)
            show_path()
        self.form_frame.columnconfigure(1, weight=1)
        self._preview()

    def _browse_save(self):
        fmt = SAVE_FORMATS.get(self.save_var.get(), "csv")
        path = filedialog.asksaveasfilename(
            title="Save results to", defaultextension="." + fmt,
            filetypes=[(fmt.upper() + " file", "*." + fmt), ("All files", "*.*")])
        if path:
            self.save_path_var.set(path)

    def _show_custom(self):
        self._clear_form(); self.current_task = None
        self.desc_label.config(text="Custom command: type ANY m365 command below "
                               "(without the leading 'm365') and press Run. "
                               "Reference: https://pnp.github.io/cli-microsoft365/")
        self.preview_box.delete("1.0", "end")

    def _collect(self): return {k: v.get() for k, v in self.field_vars}

    def _preview(self):
        if not self.current_task: return
        if self.current_task.get("workflow"):
            self.preview_box.delete("1.0", "end")
            self.preview_box.insert("1.0", WORKFLOW_PLANS[self.current_task["workflow"]])
            return
        display, argv, err = build_command(self.current_task, self._collect(),
                                           getattr(self, "current_category", ""))
        self.preview_box.delete("1.0", "end")
        if err:
            self.generated_display = None; self.generated_argv = None
            self.preview_box.insert("1.0", "(" + err + ")")
        else:
            self.generated_display = "m365 " + display; self.generated_argv = argv
            self.preview_box.insert("1.0", self.generated_display)

    def _copy(self):
        self.clipboard_clear(); self.clipboard_append(self.preview_box.get("1.0", "end").strip())

    def _preview_argv(self):
        # The command in the preview box as (text, argv) - the built command,
        # or the box's own text if it was edited. None (after telling the
        # person) when there is nothing runnable.
        command_text = self.preview_box.get("1.0", "end").strip()
        if command_text.startswith("("):
            self._preview(); command_text = self.preview_box.get("1.0", "end").strip()
        if not command_text or command_text.startswith("("):
            messagebox.showerror(APP_NAME, "Fill in the required fields first.")
            return None
        if command_text == getattr(self, "generated_display", None):
            argv = list(self.generated_argv)
        else:
            s = command_text
            if s.lower().startswith("m365 "): s = s[5:]
            argv = split_command(s)                  # v0.31
        return (command_text, argv) if argv else None

    def _save_script(self):
        # v0.6 (as GAMGUI): the previewed command as a PowerShell (.ps1) or
        # bash (.sh) script, to run later or on a schedule.
        if self.current_task and self.current_task.get("workflow"):
            messagebox.showinfo(APP_NAME, "A guided workflow runs several commands with checks "
                                "in between, so it cannot be saved as one script.")
            return
        got = self._preview_argv()
        if not got:
            return
        _text, argv = got
        default = "ps1" if os.name == "nt" else "sh"
        name = re.sub(r"[^A-Za-z0-9]+", "-", (self.current_task or {}).get("name", "m365-command")).strip("-")
        path = filedialog.asksaveasfilename(
            title="Save as script", initialfile=name + "." + default, defaultextension="." + default,
            filetypes=[("PowerShell script", "*.ps1"), ("bash script", "*.sh")])
        if not path:
            return
        kind = "sh" if path.lower().endswith(".sh") else "ps1"
        text = script_text(argv, kind, (self.current_task or {}).get("name"), APP_VERSION,
                           datetime.date.today().strftime("%m-%d-%Y"))
        try:
            with open(path, "w", encoding="ascii" if text.isascii() else "utf-8", newline="") as h:
                h.write(text)
            if kind == "sh" and os.name != "nt":
                os.chmod(path, 0o755)
        except OSError as exc:
            messagebox.showerror(APP_NAME, "Could not save the script:\n" + str(exc))
            return
        self._append_output("Saved the command as a script: " + path + "\n")

    # ---- execution ----------------------------------------------------------
    def _run(self):
        if self.running_proc is not None:
            messagebox.showinfo(APP_NAME, "A command is already running."); return
        if not self.m365_path:
            messagebox.showerror(APP_NAME, "m365 CLI not found. Install it or click Locate m365."); return
        if self.current_task and self.current_task.get("workflow"):
            self._remember_recent()
        if self.current_task and self.current_task.get("workflow") == "remove_guests":
            self._run_remove_guests(); return
        if self.current_task and self.current_task.get("workflow") == "onedrive_transfer":
            self._run_onedrive_transfer(); return
        if self.current_task and self.current_task.get("workflow") in ("staff_handoff", "compromised",
                                                                        "admin_roles", "shared_links",
                                                                        "conditional_access",
                                                                        "move_to_site",
                                                                        "team_settings",
                                                                        "remove_links",
                                                                        "external_users",
                                                                        "power_platform"):
            self._run_record_workflow(self.current_task["workflow"]); return

        # v0.23: a password box left blank on a task with random_key (Reset
        # password) gets a random password. It goes into the box so the command
        # carries it, is shown once in its own window (Copy button), and the box
        # is emptied again after the run starts - the next Run makes a new one.
        # The session log masks it like a typed password (redact_secrets).
        new_secret = ""
        random_key = self.current_task.get("random_key", "") if self.current_task else ""
        for key, var in self.field_vars:
            if random_key and key == random_key and not var.get().strip():
                new_secret = random_password()
                var.set(new_secret)
                self._preview()

        def forget_secret():
            # Empties the box again so a password made here is not reused.
            for key, var in self.field_vars:
                if key == random_key and new_secret and var.get() == new_secret:
                    var.set("")
            if new_secret:
                self._preview()

        got = self._preview_argv()
        if not got:
            forget_secret()
            return
        command_text, argv = got

        if self.current_task and self.current_task["destructive"]:
            if not messagebox.askyesno(APP_NAME + " - CONFIRM",
                    "This makes a change or deletes data:\n\n" + command_text + "\n\n"
                    + (self.current_task.get("warning") + "\n\n" if self.current_task.get("warning") else "") + "Are you sure?"):
                return

        # v0.6 "Save results to" a file: the CLI writes CSV / JSON itself.
        save_to = ""
        if self.current_task and saves_output(self.current_task) \
                and self.save_var.get() in SAVE_FORMATS:
            save_to = self.save_path_var.get().strip()
            if not save_to:
                messagebox.showerror(APP_NAME, "Choose the file to save the results to "
                                     "(Browse...), or set 'Save results to' back to Screen.")
                return
            argv = with_output_format(argv, SAVE_FORMATS[self.save_var.get()])
            command_text = "m365 " + " ".join(quote_if_needed(a) for a in argv)

        self._append_output("\n> " + command_text + "\n")
        if save_to:
            self._append_output("(saving the results to " + save_to + ")\n")
        self.run_button.config(state="disabled")
        self._remember_recent()
        if new_secret:
            self._show_secret("New password for %s - shown only now, it is not saved "
                              "anywhere. Check the output that the reset worked."
                              % self._collect().get("email", "the user"), new_secret)
            forget_secret()

        def worker():
            try:
                proc = subprocess.Popen(self._build_invocation(argv),
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, encoding="utf-8", errors="replace",
                                        stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
                self.running_proc = proc
                # v0.12: the last lines, to tell a sign-in problem (Set up the CLI).
                recent = []
                unknown = ""
                printed = False                              # v0.32: see empty_note
                if save_to:
                    # Collected, then written only if the command worked - an
                    # error message must not end up in the CSV / JSON file.
                    text = m365_setup.output_text(proc)      # v0.31
                    printed = bool(text.strip())
                    proc.wait()
                    # 0.19: an unknown command exits 0 with a help screen.
                    unknown = m365_setup.unknown_command_note(text[:2000])
                    if proc.returncode == 0 and not unknown:
                        self.output_queue.put(save_results(save_to, text))
                    elif not unknown:
                        self.output_queue.put(text)
                        recent.append(text[-20000:])
                else:
                    for line in m365_setup.output_lines(proc):     # v0.31
                        if not recent and not unknown:
                            unknown = m365_setup.unknown_command_note(line)
                        if not unknown:
                            self.output_queue.put(line)
                        printed = printed or bool(line.strip())
                        recent.append(line)
                        del recent[:-200]
                proc.wait()
                if unknown:
                    self.output_queue.put("\n" + unknown + "\n")
                    self._log("UNKNOWN COMMAND: " + m365_setup.unknown_command(unknown))
                elif proc.returncode != 0 and m365_setup.failure_note("".join(recent)):
                    # v0.26 / v0.32: say what to do about it, when M365GUI knows.
                    self.output_queue.put("\n[exit code %d]\n%s\n" % (
                        proc.returncode, m365_setup.failure_note("".join(recent))))
                elif proc.returncode != 0:
                    self.output_queue.put(
                        "\n[exit code %d]  Tip: if the error is unclear (m365 "
                        "sometimes shows 'Error: [object Object]'), re-run the "
                        "command in Custom command with --debug added to see "
                        "the real message.\n" % proc.returncode)
                    if m365_setup.setup_can_fix("".join(recent)):
                        self.output_queue.put(self._offer_setup)
                else:
                    note = m365_setup.empty_note(argv, printed)
                    self.output_queue.put(note + "\n[exit code 0]\n")
            except Exception as exc:
                self.output_queue.put("ERROR: " + str(exc) + "\n")
            finally:
                self.running_proc = None
                # v0.11: signed in / out or changed a connection -> check again.
                self.output_queue.put(lambda: self._after_task(argv))
                self.output_queue.put(None)
        threading.Thread(target=worker, daemon=True).start()

    def _capture(self, argv):
        # Run one m365 command and return (returncode, text). Used by workflows.
        # A value that cannot be passed safely (see build_invocation) comes
        # back as a failed command instead of stopping the workflow.
        try:
            proc = subprocess.Popen(self._build_invocation(argv), stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                    errors="replace", stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
        except (OSError, ValueError) as exc:
            return 1, str(exc)
        self.running_proc = proc
        out = m365_setup.output_text(proc)           # v0.31
        proc.wait(); self.running_proc = None
        return proc.returncode, out

    def _ask_confirm(self, summary):
        event = threading.Event(); result = {"ok": False}
        self.output_queue.put(("confirm", summary, event, result))
        event.wait(); return result["ok"]

    def _ask_yesno(self, summary):
        # A plain Yes/No question from a workflow thread (answered on the
        # window's thread in _poll_output).
        event = threading.Event(); result = {"ok": False}
        self.output_queue.put(("yesno", summary, event, result))
        event.wait(); return result["ok"]

    def _run_onedrive_transfer(self):
        # 'Copy a user's OneDrive files to another user' - see transfer_onedrive.
        self.workflow_cancel = False
        self.run_button.config(state="disabled")
        values = self._collect()
        stamp = datetime.datetime.now().strftime("%m-%d-%Y_%H-%M-%S")
        who = re.sub(r"[^A-Za-z0-9._-]", "_", (values.get("from") or "").split("@")[0])
        report = os.path.join(LOG_DIR, "OneDrive-Copy_%s_%s.csv" % (who, stamp))

        def worker():
            try:
                transfer_onedrive(self._capture, self.output_queue.put, self._ask_yesno,
                                  lambda: self.workflow_cancel, values, report)
            except Exception as exc:
                self.output_queue.put("WORKFLOW ERROR: " + str(exc) + "\n")
            finally:
                self.running_proc = None
                self.output_queue.put(None)
        threading.Thread(target=worker, daemon=True).start()

    def _run_remove_guests(self):
        self.workflow_cancel = False
        self.run_button.config(state="disabled")

        def worker():
            try:
                # v0.9: the steps live in m365_workflows (shared with the
                # browser version); the type-DELETE question stays here.
                remove_all_guests(self._capture, self.output_queue.put, self._ask_confirm,
                                  lambda: self.workflow_cancel)
            except Exception as exc:
                self.output_queue.put("WORKFLOW ERROR: " + str(exc) + "\n")
            finally:
                self.running_proc = None
                self.output_queue.put(None)
        threading.Thread(target=worker, daemon=True).start()

    def _stop(self):
        self.workflow_cancel = True
        proc = self.running_proc
        if proc is None: return
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
            else:
                proc.kill()
            self._append_output("\n[stopped by user]\n")
        except Exception as exc:
            self._append_output("\n[stop failed: " + str(exc) + "]\n")

    def _poll_output(self):
        try:
            while True:
                try:
                    line = self.output_queue.get_nowait()
                except queue.Empty:
                    break
                if line is None:
                    self.run_button.config(state="normal")
                elif callable(line):
                    line()                      # UI work handed over from a thread
                elif isinstance(line, tuple) and line[0] == "yesno":
                    _tag, summary, event, result = line
                    try:
                        result["ok"] = messagebox.askyesno(APP_NAME + " - CONFIRM", summary,
                                                           parent=self)
                    finally:
                        event.set()
                elif isinstance(line, tuple) and line[0] == "confirm":
                    _tag, summary, event, result = line
                    try:
                        ans = simpledialog.askstring(APP_NAME + " - CONFIRM DELETE",
                                summary + "\n\nType DELETE to proceed (anything else cancels):",
                                parent=self)
                        result["ok"] = (ans == "DELETE")
                    finally:
                        event.set()
                else:
                    self._append_output(line)
        except Exception as exc:
            try: self._append_output("\n[poll error: " + str(exc) + "]\n")
            except Exception: pass
        finally:
            self.after(100, self._poll_output)

    def _append_output(self, text):
        self.output_box.insert("end", text); self.output_box.see("end")
        try:
            # v0.9: passwords are masked in the log file (redact_secrets) - the
            # window still shows the command as typed.
            with open(self.log_path, "a", encoding="utf-8") as h: h.write(redact_secrets(text))
        except OSError:
            pass

    def _locate(self):
        path = filedialog.askopenfilename(title="Locate m365",
                filetypes=[("m365 CLI", "m365.cmd;m365.exe;m365.ps1;m365"), ("All files", "*.*")])
        if path:
            self.m365_path = path
            self.path_label.config(text="m365: " + path)
            self._refresh_account()
            if not self.config_parser.has_section(APP_NAME.lower()):
                self.config_parser.add_section(APP_NAME.lower())
            self.config_parser.set(APP_NAME.lower(), "m365_path", path)
            with open(INI_PATH, "w", encoding="utf-8") as h:
                self.config_parser.write(h)

    # ---- settings in m365gui.ini --------------------------------------------
    def _setting(self, name, default=""):
        return self.config_parser.get(APP_NAME.lower(), name, fallback=default)

    def _save_setting(self, name, value):
        try:
            if not self.config_parser.has_section(APP_NAME.lower()):
                self.config_parser.add_section(APP_NAME.lower())
            self.config_parser.set(APP_NAME.lower(), name, value)
            with open(INI_PATH, "w", encoding="utf-8") as h:
                self.config_parser.write(h)
        except Exception:
            pass                        # a read-only ini must not break the app

    def _log(self, text):
        # A line for the session log only (not the output box).
        try:
            with open(self.log_path, "a", encoding="utf-8") as h:
                h.write("[" + datetime.datetime.now().strftime("%m-%d-%Y %H:%M:%S")
                        + "] " + text + "\n")
        except OSError:
            pass

    # ---- v0.12: "Set up the CLI" window - Node.js, the CLI, its app, sign in ---
    # Gabe 10-27-2026 (as GAMGUI 2.97's Set up GAM): install the CLI and sign
    # in from a pop-up that only appears when needed. The facts are in
    # m365_setup.py; 'm365 setup', 'm365 login' and winget run in their own
    # terminal window (questions, a browser sign-in, a license to accept).
    def _auto_open_setup(self, account_line):
        if getattr(self, "_setup_offered", False):
            return
        self._setup_offered = True
        if "m365 not found" in account_line:
            reason = "M365GUI could not find the CLI for Microsoft 365 on this computer."
        elif "Node.js is not ready" in account_line:
            reason = m365_setup.NODE_NOT_READY
        elif "Node.js" in account_line:
            reason = "Node.js is not installed - the CLI for Microsoft 365 needs it."
        else:
            reason = "The CLI for Microsoft 365 is not signed in."
        self._open_setup(reason)

    def _offer_setup(self):
        # After a command failed with a sign-in error: ask once per session.
        if getattr(self, "_setup_error_offered", False):
            return
        self._setup_error_offered = True
        if messagebox.askyesno(APP_NAME, "That looks like a sign-in problem.\n\nOpen Set "
                               "up the CLI (set up its app, sign in again)?"):
            self._open_setup()

    def _open_setup(self, reason=""):
        win = getattr(self, "_setup_win", None)
        if win is not None and win.winfo_exists():
            win.deiconify()
            win.lift()
            self._setup_check()
            return
        win = tk.Toplevel(self)
        self._setup_win = win
        win.title(APP_NAME + " - Set up the CLI for Microsoft 365")
        win.transient(self)
        body = ttk.Frame(win, padding=10)
        body.pack(fill="both", expand=True)
        if reason:
            ttk.Label(body, text=reason, foreground="#b3261e", wraplength=600,
                      justify="left").pack(anchor="w", pady=(0, 6))
        ttk.Label(body, wraplength=600, justify="left", text=(
            "Everything the CLI for Microsoft 365 needs, in order. Steps 3 and 4 open "
            "their own window and a web browser: finish there, then click Check again.")
            ).pack(anchor="w")
        self._setup_status = {}

        def row(number, title, buttons):
            box = ttk.LabelFrame(body, text="%d. %s" % (number, title), padding=6)
            box.pack(fill="x", pady=4)
            status = ttk.Label(box, text="(checking...)", wraplength=580, justify="left")
            status.pack(anchor="w")
            line = ttk.Frame(box)
            line.pack(anchor="w", pady=(4, 0))
            for text, command in buttons:
                ttk.Button(line, text=text, command=command).pack(side="left", padx=(0, 6))
            return status

        self._setup_status["node"] = row(1, "Node.js", [
            ("Install Node.js...", self._setup_install_node)])
        self._setup_status["cli"] = row(2, "CLI for Microsoft 365", [
            ("Install the CLI...", self._setup_install_cli), ("Locate m365...", self._locate)])
        self._setup_status["app"] = row(3, "The CLI's app in your tenant (m365 setup)", [
            ("Run m365 setup", lambda: self._setup_launch(m365_setup.SETUP_COMMAND,
                                                          "m365 setup"))])
        self._setup_status["login"] = row(4, "Sign in", [
            ("Sign in (web browser)", lambda: self._setup_launch(
                m365_setup.login_command("browser"), "m365 login")),
            ("Sign in with a code", lambda: self._setup_launch(
                m365_setup.login_command("deviceCode"), "m365 login"))])
        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(buttons, text="Close", command=win.destroy).pack(side="right")
        ttk.Button(buttons, text="Check again", command=self._setup_check).pack(side="right", padx=6)
        self._setup_check()

    def _setup_set(self, key, text):
        label = getattr(self, "_setup_status", {}).get(key)
        win = getattr(self, "_setup_win", None)
        if label is not None and win is not None and win.winfo_exists():
            label.config(text=text)

    def _setup_check(self):
        # Node.js, the CLI, its app ID and the sign-in - in the background.
        for key in ("node", "cli", "app", "login"):
            self._setup_set(key, "(checking...)")
        if not self.m365_path:
            # Installed a moment ago (or by hand): look again.
            self.m365_path = find_m365(self._setting("m365_path", ""))
            if self.m365_path:
                self.path_label.config(text="m365: " + self.m365_path)
        m365 = self.m365_path

        def worker():
            node = find_node(os.path.dirname(m365) if m365 else "")
            node_version, node_note = "", ""
            if node:
                try:
                    answer = subprocess.run(
                        [node, "--version"], capture_output=True, text=True, timeout=30,
                        stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
                    node_version = (answer.stdout or "").strip()
                    # v0.17: nvm's stand-in node.exe with no version chosen.
                    if m365_setup.node_not_ready((answer.stdout or "") + (answer.stderr or "")):
                        node_version, node_note = "", m365_setup.NODE_NOT_READY
                except Exception:
                    node_version = ""
            cli_version, app_ok, account = "", False, account_text(m365, self._quiet_run)
            if m365 and node:
                rc, out = self._quiet_run(["version"])
                found = re.search(r"\d+\.\d+\.\d+", out or "")
                cli_version = found.group(0) if rc == 0 and found else ""
                rc, out = self._quiet_run(m365_setup.CLIENT_ID_COMMAND)
                app_ok = m365_setup.app_id_set(rc, out)
            self.output_queue.put(lambda: self._setup_show(
                node, node_version, m365, cli_version, app_ok, account, node_note))
        threading.Thread(target=worker, daemon=True).start()

    def _setup_show(self, node, node_version, m365, cli_version, app_ok, account,
                    node_note=""):
        changed = account != self.account_label.cget("text")
        if node and node_note:
            # v0.17: found a node.exe, but it is nvm's stand-in with no version.
            self._setup_set("node", "Found %s, but it did not answer. %s" % (node, node_note))
        else:
            self._setup_set("node", "Installed: Node.js %s  (%s)" % (node_version or "?", node)
                            if node else "Node.js was not found. The CLI runs on it - install "
                            "it first.")
        if m365 and cli_version:
            self._setup_set("cli", "Installed: CLI for Microsoft 365 %s  (%s)" % (cli_version, m365))
        elif m365:
            self._setup_set("cli", "Found %s, but it did not answer%s." % (
                m365, " (install Node.js first)" if not node or node_note else ""))
        else:
            self._setup_set("cli", "The CLI was not found. Install it (npm install -g %s), "
                            "or Locate m365... if it is somewhere M365GUI did not look."
                            % m365_setup.NPM_PACKAGE)
        if app_ok:
            self._setup_set("app", "Set up: the CLI has an app ID. Run m365 setup again only "
                            "to switch to another app.")
        elif m365 and cli_version:
            self._setup_set("app", "Not set up yet. 'm365 setup' asks whether to create an "
                            "app registration for the CLI in your tenant (a Global admin "
                            "consents to its permissions) or to use an existing one. "
                            "SharePoint and OneDrive tasks need it.")
        else:
            self._setup_set("app", "Install the CLI first.")
        if m365_setup.signed_in(account):
            self._setup_set("login", account + ". Sign in again to add another account "
                            "(the Connection list switches between them).")
        elif app_ok:
            self._setup_set("login", "Not signed in. Sign in in the web browser, or with a "
                            "code you type on any device.")
        else:
            self._setup_set("login", "Set up the CLI's app first (step 3) - signing in needs it.")
        if changed:
            # Signed in (or out) in the setup window: "Signed in as", the
            # Connection list and the Pick... group list are read again.
            self._after_task(["login"])

    def _setup_launch(self, argv, title):
        # 'm365 setup' / 'm365 login' in their own terminal window.
        parent = getattr(self, "_setup_win", None) or self
        if not self.m365_path:
            messagebox.showinfo(APP_NAME, "Install the CLI first (step 2).", parent=parent)
            return
        try:
            full = self._build_invocation(argv)
        except ValueError as exc:
            messagebox.showerror(APP_NAME, str(exc), parent=parent)
            return
        command = m365_setup.console_command(full, title, platform.system())
        shown = "m365 " + " ".join(argv)
        if not command:
            messagebox.showinfo(APP_NAME, "M365GUI found no terminal program to open. Run "
                                "this in a terminal:\n\n" + shown, parent=parent)
            return
        try:
            subprocess.Popen(command)
        except OSError as exc:
            messagebox.showerror(APP_NAME, "Could not open a terminal window: %s\n\nRun this "
                                 "in a terminal:\n\n%s" % (exc, shown), parent=parent)
            return
        self._append_output("\n[Set up the CLI - launched in its own window: " + shown + "]\n"
                            "Finish there, then click Check again in Set up the CLI.\n")
        self._log("SETUP LAUNCH: " + shown)

    def _setup_install_node(self):
        parent = getattr(self, "_setup_win", None) or self
        kind, what = m365_setup.node_install_plan(platform.system())
        if kind == "download":
            if messagebox.askyesno(APP_NAME, "Node.js is installed from its own website. "
                                   "Open the download page?\n\n" + what
                                   + "\n\nInstall the LTS version, then click Check again.",
                                   parent=parent):
                webbrowser.open(what)
            return
        if not messagebox.askyesno(APP_NAME + " - Install Node.js", (
                "Install Node.js (LTS) with winget?\n\n" + " ".join(what) + "\n\nA window "
                "opens: winget shows Node.js's license to accept, and Windows asks for "
                "administrator approval. When it has finished, click Check again."),
                parent=parent):
            return
        command = m365_setup.console_command(what, "Install Node.js", "Windows")
        try:
            subprocess.Popen(command)
        except OSError as exc:
            messagebox.showerror(APP_NAME, "Could not start winget: %s" % exc, parent=parent)
            return
        self._append_output("\n[Set up the CLI - installing Node.js in its own window: "
                            + " ".join(what) + "]\n")
        self._log("SETUP: winget install " + m365_setup.WINGET_NODE_ID)

    def _setup_install_cli(self):
        # 'npm install -g @pnp/cli-microsoft365', its output in the output pane.
        parent = getattr(self, "_setup_win", None) or self
        if self.running_proc is not None or str(self.run_button.cget("state")) == "disabled":
            messagebox.showinfo(APP_NAME, "A task is running - install the CLI when it has "
                                "finished.", parent=parent)
            return
        node = find_node(os.path.dirname(self.m365_path) if self.m365_path else "")
        npm = m365_setup.find_npm(node)
        if not node or not npm:
            messagebox.showinfo(APP_NAME, "Install Node.js first (step 1) - npm, which "
                                "installs the CLI, comes with it.", parent=parent)
            return
        # 0.18: an update goes into the folder the CLI in use came from.
        command = m365_setup.npm_install_command(npm, self.m365_path)
        if not messagebox.askyesno(APP_NAME + " - Install the CLI", (
                "Install (or update) the CLI for Microsoft 365?\n\n"
                + " ".join(quote_if_needed(a) for a in command) + "\n\nnpm downloads it "
                "from the npm registry. It takes a minute or two."), parent=parent):
            return
        self.run_button.config(state="disabled")
        self._setup_set("cli", "Installing - see the output pane...")
        put = self.output_queue.put
        put("\n===== INSTALL THE CLI FOR MICROSOFT 365 =====\n> "
            + " ".join(quote_if_needed(a) for a in command) + "\n")
        self._log("SETUP: npm install -g " + m365_setup.NPM_PACKAGE)

        def worker():
            lines = []
            try:
                proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, encoding="utf-8", errors="replace",
                                        stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
                self.running_proc = proc
                for line in proc.stdout:
                    put(line)
                    lines.append(line)
                    del lines[:-200]
                proc.wait()
                if proc.returncode == 0:
                    put("\nThe CLI is installed.\n")
                else:
                    hint = m365_setup.npm_failure_hint("".join(lines))
                    put("\nnpm stopped with exit code %d.%s\n" % (
                        proc.returncode, (" " + hint) if hint else ""))
            except Exception as exc:
                put("\nERROR: " + str(exc) + "\n")
            finally:
                self.running_proc = None
                put(None)
                put(self._setup_after_cli)
        threading.Thread(target=worker, daemon=True).start()

    def _setup_after_cli(self):
        found = find_m365("")
        if found:
            self.m365_path = found
            self.path_label.config(text="m365: " + found)
            self._save_setting("m365_path", found)
            self._refresh_account()
        if getattr(self, "_setup_win", None) is not None and self._setup_win.winfo_exists():
            self._setup_check()

    # ---- Help menu: updates, What's new, About (v0.5, as in GAMGUI) ----------
    def _build_menu(self):
        bar = tk.Menu(self)
        # v0.12 (as GAMGUI 2.97's Settings menu): install Node.js and the
        # CLI, set up the CLI's app and sign in, in one window.
        settings = tk.Menu(bar, tearoff=0)
        settings.add_command(label="Set up the CLI (install / sign in)...",
                             command=self._open_setup)
        settings.add_command(label="Locate m365...", command=self._locate)
        settings.add_separator()
        self.dark_var = tk.BooleanVar(value=self.dark_mode)
        settings.add_checkbutton(label="Dark mode", variable=self.dark_var,
                                 command=self._toggle_dark)
        bar.add_cascade(label="Settings", menu=settings)
        helpm = tk.Menu(bar, tearoff=0)
        # v0.30: the manual first - what most people open the Help menu for.
        helpm.add_command(label="Manual", command=lambda: self._open_manual(pdf=False))
        helpm.add_command(label="Manual as PDF", command=lambda: self._open_manual(pdf=True))
        helpm.add_separator()
        helpm.add_command(label="Check for updates now",
                          command=lambda: self._check_updates_async(False))
        self.check_updates_var = tk.BooleanVar(value=self.check_updates)
        helpm.add_checkbutton(label="Check for updates at startup",
                              variable=self.check_updates_var,
                              command=self._toggle_check_updates)
        self.auto_install_var = tk.BooleanVar(value=self.auto_install_updates)
        helpm.add_checkbutton(label="Install updates automatically (no question)",
                              variable=self.auto_install_var,
                              command=self._toggle_auto_install)
        self.whats_new_var = tk.BooleanVar(value=self.show_whats_new)
        helpm.add_checkbutton(label="Show What's new after an update",
                              variable=self.whats_new_var,
                              command=self._toggle_whats_new)
        helpm.add_command(label="What's new", command=lambda: self._show_whats_new(None))
        helpm.add_separator()
        helpm.add_command(label="Releases page (all versions)",
                          command=lambda: webbrowser.open(UPDATE_RELEASES_URL))
        # v0.29 (Windows): folders other people can change - check now, and
        # the startup warning on / off.
        if os.name == "nt":
            helpm.add_separator()
            helpm.add_command(label="Check for folders other people can change...",
                              command=lambda: self._check_folders_async(auto=False))
            self.folder_warning_var = tk.BooleanVar(value=self.folder_warning)
            helpm.add_checkbutton(
                label="Warn at startup about folders other people can change",
                variable=self.folder_warning_var, command=self._toggle_folder_warning)
            helpm.add_separator()
        helpm.add_command(label="About " + APP_NAME, command=self._show_about)
        bar.add_cascade(label="Help", menu=helpm)
        self.config(menu=bar)

    # ---- light / dark (v0.12, as GAMGUI) -------------------------------------
    def _apply_theme(self):
        # Repaint in the current mode. ttk widgets are styled by class, so
        # ones made later (forms, pop-ups) match too; the classic Tk widgets
        # are colored directly (the two boxes) or through the option database
        # (Pick... lists, pop-up windows and What's new, made later).
        p = DARK_PALETTE if self.dark_mode else LIGHT_PALETTE
        style = self.style
        if self.dark_mode:
            style.theme_use("clam")
            style.configure(".", background=p["bg"], foreground=p["fg"],
                            fieldbackground=p["entry_bg"], bordercolor=p["entry_bg"],
                            lightcolor=p["bg"], darkcolor=p["bg"],
                            troughcolor=p["trough"], insertcolor=p["fg"],
                            arrowcolor=p["fg"])
            for name in ("TFrame", "TPanedwindow", "TLabelframe"):
                style.configure(name, background=p["bg"])
            for name in ("TLabel", "TLabelframe.Label", "TCheckbutton"):
                style.configure(name, background=p["bg"], foreground=p["fg"])
            style.configure("TButton", background=p["button_bg"], foreground=p["fg"])
            style.map("TButton",
                      background=[("active", p["button_active"]), ("disabled", p["bg"])],
                      foreground=[("disabled", p["disabled"])])
            style.map("TCheckbutton", background=[("active", p["bg"])])
            style.configure("TEntry", fieldbackground=p["entry_bg"],
                            foreground=p["fg"], insertcolor=p["fg"])
            style.map("TEntry", fieldbackground=[("readonly", p["entry_bg"])])
            style.configure("TCombobox", fieldbackground=p["entry_bg"],
                            foreground=p["fg"], background=p["button_bg"],
                            arrowcolor=p["fg"])
            style.map("TCombobox",
                      fieldbackground=[("readonly", p["entry_bg"])],
                      foreground=[("readonly", p["fg"])],
                      selectbackground=[("readonly", p["entry_bg"])],
                      selectforeground=[("readonly", p["fg"])])
            style.configure("Treeview", background=p["entry_bg"],
                            fieldbackground=p["entry_bg"], foreground=p["fg"])
            style.map("Treeview", background=[("selected", p["select_bg"])],
                      foreground=[("selected", p["select_fg"])])
        else:
            style.theme_use(self._default_theme)
            if not getattr(self, "_theme_painted", False):
                return      # never dark this session: keep the native colors untouched
        self._theme_painted = True
        for pattern, key in (("*TCombobox*Listbox.background", "entry_bg"),
                             ("*TCombobox*Listbox.foreground", "fg"),
                             ("*TCombobox*Listbox.selectBackground", "select_bg"),
                             ("*TCombobox*Listbox.selectForeground", "select_fg"),
                             ("*Listbox.background", "entry_bg"),
                             ("*Listbox.foreground", "fg"),
                             ("*Listbox.selectBackground", "select_bg"),
                             ("*Listbox.selectForeground", "select_fg"),
                             ("*Text.background", "entry_bg"),
                             ("*Text.foreground", "fg"),
                             ("*Text.insertBackground", "fg"),
                             ("*Toplevel.background", "bg")):
            self.option_add(pattern, p[key])
        self.configure(bg=p["bg"])
        for box in (getattr(self, "preview_box", None), getattr(self, "output_box", None)):
            if box is not None:
                box.configure(bg=p["entry_bg"], fg=p["fg"], insertbackground=p["fg"],
                              selectbackground=p["select_bg"],
                              selectforeground=p["select_fg"])

    def _toggle_dark(self):
        # Flip the mode, repaint, and remember it for next time.
        self.dark_mode = bool(self.dark_var.get())
        self._apply_theme()
        self._save_setting("dark_mode", "true" if self.dark_mode else "false")

    def _toggle_check_updates(self):
        self.check_updates = bool(self.check_updates_var.get())
        self._save_setting("check_updates", "true" if self.check_updates else "false")

    def _toggle_auto_install(self):
        # v0.19: it acts on the startup check, so switching it on switches
        # that on too.
        self.auto_install_updates = bool(self.auto_install_var.get())
        self._save_setting("auto_install_updates",
                           "true" if self.auto_install_updates else "false")
        if self.auto_install_updates and not self.check_updates:
            self.check_updates = True
            self.check_updates_var.set(True)
            self._save_setting("check_updates", "true")
        self._log("Install updates automatically: " + ("on" if self.auto_install_updates else "off"))

    def _check_silent_update_result(self):
        # v0.19: an automatic update records the version it went for. If this
        # copy is still older, it did not finish: say so once, and ask before
        # trying that version again (so a failing update can never loop).
        pending = self._setting("silent_update_pending", "")
        if not pending:
            return
        self._save_setting("silent_update_pending", "")
        if self._version_tuple(APP_VERSION) >= self._version_tuple(pending):
            self._log("Automatic update to " + pending + " finished.")
            return
        self._save_setting("silent_update_failed", pending)
        self._log("Automatic update to " + pending + " did not finish (still "
                  + APP_VERSION + ").")
        # 12-10-2026: the updater logs next to this copy's own logs (LOG_DIR):
        # the portable folder for a portable copy, %LOCALAPPDATA% for the
        # installed one (an administrator update no longer writes into a
        # folder other users can change).
        where = os.path.join(LOG_DIR, "M365GUI-Update.log"
                             if sys.platform == "win32" else "m365gui-update.log")
        messagebox.showwarning(
            APP_NAME + " - Automatic update",
            "The automatic update to " + pending + " did not finish, so this is still "
            + APP_VERSION + ".\n\nDetails: " + where + "\n\n" + APP_NAME
            + " will ask before trying " + pending + " again.")

    def _silent_update_blocker(self, tag):
        # v0.19: "" when this copy can update itself with no question.
        import platform
        system = platform.system()
        posix_kind, exe_install, updater_present = "", False, True
        if system == "Windows":
            appdir = app_dir()
            reg = registry_exe_install()
            exe_install = bool(reg and _same_path(appdir, reg.get("location", "")))
            updater_present = os.path.isfile(os.path.join(appdir, "updatem365gui.ps1"))
        else:
            posix_kind, _target = m365_update.install_kind(
                system, sys.executable, getattr(sys, "frozen", False),
                lambda path: os.access(path, os.W_OK))
        return m365_update.silent_update_blocker(
            system, getattr(sys, "frozen", False), self.running_proc is not None,
            exe_install, updater_present, posix_kind,
            self._setting("silent_update_failed", ""), tag)

    def _silent_self_update(self, tag):
        # v0.19: the update with no question. Windows: the bundled updater,
        # hidden (-Quiet), waits for M365GUI to close, updates the portable
        # copy and reopens it (-Launch; it reopens the old copy if the update
        # fails). macOS / Linux: the same built-in updater as after a yes.
        self._save_setting("silent_update_pending", tag)
        self._log("Automatic update: " + APP_VERSION + " -> " + tag
                  + " ('Install updates automatically' is on - no question)")
        if sys.platform != "win32":
            self._self_update_posix(tag)
            return
        appdir = app_dir()
        updater = os.path.join(appdir, "updatem365gui.ps1")
        inner = ("Start-Sleep -Seconds 3; & '" + updater.replace("'", "''")
                 + "' -InstallType zip -InstallRoot '" + appdir.replace("'", "''")
                 + "' -Quiet -Launch")
        try:
            subprocess.Popen(
                ["powershell", "-ExecutionPolicy", "Bypass", "-NoProfile",
                 "-WindowStyle", "Hidden", "-Command", inner],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        except Exception as exc:
            self._log("Automatic update could not start: " + str(exc))
            self._save_setting("silent_update_pending", "")
            self._prompt_update(tag)
            return
        self._update_in_progress = True
        self.destroy()

    def _toggle_whats_new(self):
        self.show_whats_new = bool(self.whats_new_var.get())
        self._save_setting("show_whats_new", "true" if self.show_whats_new else "false")

    def _open_manual(self, pdf=False):
        # v0.30: Help > Manual and Help > Manual as PDF. The manual is the
        # program's GitHub wiki; the PDF is the same text in one file, for
        # printing or reading offline. Both open in the default web browser.
        url = MANUAL_PDF_URL if pdf else MANUAL_URL
        try:
            opened = webbrowser.open(url)
        except Exception:                     # no usable browser at all
            opened = False
        if not opened:
            # No browser could be started (for example on a computer without
            # a desktop session): show the address so it can be copied.
            messagebox.showinfo(APP_NAME, "Open this address in a web browser:\n\n" + url,
                                parent=self)

    def _show_about(self):
        messagebox.showinfo("About " + APP_NAME,
                            APP_NAME + " " + APP_VERSION + "\n\nA graphical front-end "
                            "for the CLI for Microsoft 365.\n" + UPDATE_RELEASES_URL)

    # ---- folders other people can change (v0.29) -------------------------------
    def _folder_targets(self):
        # (label, folder, program) for each program M365GUI runs: itself
        # (the .exe, or M365GUI.py from source), the m365 CLI's wrapper (its
        # npm folder holds the CLI's code too) and Node.js, which runs it.
        me = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
        out = [("M365GUI", app_dir(), me)]
        cli = self.m365_path or ""
        if cli and os.path.isabs(cli) and os.path.isfile(cli):
            out.append(("m365 CLI", os.path.dirname(cli), cli))
            node = find_node(os.path.dirname(cli))
            if node and os.path.isabs(node) and os.path.isfile(node):
                out.append(("Node.js", os.path.dirname(node), node))
        return out

    def _check_folders_async(self, auto):
        # Reads the permissions on a background thread (a network folder can
        # be slow); the UI thread looks for the result every 200 ms (tkinter
        # must never be called from the worker thread).
        if os.name != "nt":
            return
        targets = self._folder_targets()
        result = []

        def work():
            found = []
            for label, folder, program in targets:
                finding = folder_safety.check(label, folder, program)
                if finding:
                    found.append(finding)
            result.append(found)

        def wait(tries=0):
            if result:
                self._on_folder_check(result[0], targets, auto)
            elif tries < 300:                     # give up after a minute
                self.after(200, lambda: wait(tries + 1))
        threading.Thread(target=work, daemon=True).start()
        self.after(200, wait)

    def _on_folder_check(self, found, targets, auto):
        for f in found:
            self._log("Folder check: " + f["label"] + " (" + (f["program"] or f["folder"])
                      + ") can be changed by " + ", ".join(f["groups"])
                      + " - found on " + f["where"])
        if auto:
            if not self.folder_warning:
                return
            shown = [f for f in found if folder_safety.key(f["folder"]) not in self.folder_ignore]
            if shown:
                self._folder_window(shown, auto=True)
            return
        if not found:
            messagebox.showinfo(
                APP_NAME + " - Folders",
                "No problem found: only administrators (or you alone) can change "
                "the folders these programs run from:\n\n"
                + "\n".join("  " + label + ": " + program for label, _f, program in targets))
            return
        self._folder_window(found, auto=False)

    def _folder_window(self, found, auto):
        # The warning. auto=True (startup): Remind me next time / Don't warn
        # me about these folders. auto=False (Help menu): Close, and "Warn me
        # again" for folders the person chose not to be warned about.
        palette = DARK_PALETTE if self.dark_mode else LIGHT_PALETTE
        win = tk.Toplevel(self)
        win.title(APP_NAME + " - A folder other people can change")
        win.configure(bg=palette["bg"])
        win.transient(self)
        win.geometry("760x400")
        box = scrolledtext.ScrolledText(win, wrap="word", width=90, height=16)
        box.configure(bg=palette["entry_bg"], fg=palette["fg"],
                      insertbackground=palette["fg"])
        box.pack(fill="both", expand=True, padx=8, pady=(8, 4))
        box.insert("1.0",
                   "Other people who sign in to this computer can change the folder "
                   "these programs run from:\n\n" + folder_safety.describe(found)
                   + "\n\nAny of them could put their own program in its place. The "
                   "next time you open it, their program would run as YOU - with "
                   "your Microsoft 365 administrator sign-in.\n\nHow to fix... "
                   "shows two ways: install it in C:\\Program Files (which only "
                   "administrators can change), or secure the folder yourself with "
                   "a few commands.\n\nIf you accept the risk: 'Don't warn me about "
                   "these folders' (a different folder still warns), or turn the "
                   "warning off for good with Help > Warn at startup about folders "
                   "other people can change.")
        box.configure(state="disabled")
        buttons = ttk.Frame(win)
        buttons.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Button(buttons, text="How to fix...",
                   command=lambda: self._folder_fix_window(found)).pack(side="left")
        if auto:
            def ignore():
                for f in found:
                    k = folder_safety.key(f["folder"])
                    if k not in self.folder_ignore:
                        self.folder_ignore.append(k)
                self._save_folder_ignore()
                win.destroy()
            ttk.Button(buttons, text="Remind me next time",
                       command=win.destroy).pack(side="right")
            ttk.Button(buttons, text="Don't warn me about these folders",
                       command=ignore).pack(side="right", padx=(0, 8))
        else:
            ttk.Button(buttons, text="Close", command=win.destroy).pack(side="right")
            quiet = [f for f in found if folder_safety.key(f["folder"]) in self.folder_ignore]
            if quiet or not self.folder_warning:
                def again():
                    keys = [folder_safety.key(f["folder"]) for f in found]
                    self.folder_ignore = [k for k in self.folder_ignore if k not in keys]
                    self._save_folder_ignore()
                    if not self.folder_warning:
                        self.folder_warning_var.set(True)
                        self._toggle_folder_warning()
                    win.destroy()
                ttk.Button(buttons, text="Warn me about these at startup again",
                           command=again).pack(side="right", padx=(0, 8))

    def _folder_fix_text(self, found):
        # folder_safety.fix_text with M365GUI's own advice for each program.
        hints, notes = {}, {}
        if getattr(sys, "frozen", False):
            reg = registry_exe_install()
            location = (reg or {}).get("location", "")
            if location and not _same_path(location, app_dir()):
                hints["M365GUI"] = ("M365GUI is already installed in " + location
                                    + " (Setup.exe). Use that copy (Start menu) and "
                                    "delete this one: " + app_dir() + " - and any "
                                    "shortcuts to it.")
            else:
                hints["M365GUI"] = ("download M365GUI-" + APP_VERSION + "-Setup.exe "
                                    "from the Releases page (button below) and run it. "
                                    "It installs M365GUI in C:\\Program Files\\M365GUI, "
                                    "which only administrators can change, and later "
                                    "updates go there too. Then delete this copy ("
                                    + app_dir() + ") and any shortcuts to it.")
                if _same_path(DATA_DIR, app_dir()):
                    hints["M365GUI"] += (" To keep your settings, copy m365gui.ini from "
                                         "this folder to %LOCALAPPDATA%\\M365GUI first.")
        hints["m365 CLI"] = ("install the CLI with npm's own default folder - in your "
                             "profile (%APPDATA%\\npm), which only you can change: "
                             "Settings > Set up the CLI, then Settings > Locate m365...")
        hints["Node.js"] = ("reinstall Node.js with its own installer (Settings > Set "
                            "up the CLI uses winget). It installs in C:\\Program "
                            "Files\\nodejs, which only administrators can change.")
        writes = ("Only administrators can change a secured folder. Anything that "
                  "writes into it then needs 'Run as administrator' (or a different "
                  "folder):\n"
                  "  - the in-app updater of a portable M365GUI copy kept there;\n"
                  "  - npm updating a CLI installed there;\n"
                  "  - scripts that save logs or files there.\n"
                  "A portable M365GUI keeps its settings next to it; once it cannot\n"
                  "write there, it keeps them in %LOCALAPPDATA%\\M365GUI instead - copy\n"
                  "m365gui.ini there first to keep them.")
        closing = ("Check again any time: Help > Check for folders other people can "
                   "change... If you accept the risk, turn the startup warning off "
                   "there too.")
        return folder_safety.fix_text(APP_NAME, found, hints, writes, notes, closing)

    def _folder_fix_window(self, found):
        palette = DARK_PALETTE if self.dark_mode else LIGHT_PALETTE
        win = tk.Toplevel(self)
        win.title(APP_NAME + " - How to fix a folder other people can change")
        win.configure(bg=palette["bg"])
        win.transient(self)
        win.geometry("900x600")
        box = scrolledtext.ScrolledText(win, wrap="none", width=110, height=32,
                                        font=("Consolas", 10))
        box.configure(bg=palette["entry_bg"], fg=palette["fg"],
                      insertbackground=palette["fg"])
        box.pack(fill="both", expand=True, padx=8, pady=(8, 4))
        box.insert("1.0", self._folder_fix_text(found))
        box.configure(state="disabled")
        buttons = ttk.Frame(win)
        buttons.pack(fill="x", padx=8, pady=(0, 8))

        def copy():
            self.clipboard_clear()
            self.clipboard_append(folder_safety.all_commands(found))
            messagebox.showinfo(APP_NAME, "The commands are on the clipboard. Paste "
                                "them into Command Prompt opened with 'Run as "
                                "administrator'.", parent=win)
        ttk.Button(buttons, text="Copy the commands", command=copy).pack(side="left")
        ttk.Button(buttons, text="Releases page (Setup.exe)",
                   command=lambda: webbrowser.open(UPDATE_RELEASES_URL)).pack(
                       side="left", padx=(8, 0))
        ttk.Button(buttons, text="Close", command=win.destroy).pack(side="right")

    def _save_folder_ignore(self):
        # '%' doubled: m365gui.ini is read with interpolation, where a single
        # '%' in a folder name would make the whole file unreadable.
        self._save_setting("folder_warning_ignore",
                           "|".join(self.folder_ignore).replace("%", "%%"))

    def _toggle_folder_warning(self):
        # Help > Warn at startup about folders other people can change.
        self.folder_warning = bool(self.folder_warning_var.get())
        self._save_setting("folder_warning", "true" if self.folder_warning else "false")

    def _startup_checks(self):
        # Once, shortly after the window opens: What's new (if this copy was
        # just updated), then the silent update check.
        self._maybe_show_whats_new()
        self._check_silent_update_result()           # v0.19
        if self.check_updates:
            self._check_updates_async(True)
        # v0.29: a folder other people can change? (Windows)
        if os.name == "nt" and self.folder_warning:
            self.after(1000, lambda: self._check_folders_async(auto=True))

    def _maybe_show_whats_new(self):
        # The version that last ran is kept in m365gui.ini. A first run just
        # records it; a NEWER version than last time shows What's new once.
        last = self._setting("last_version", "")
        self._save_setting("last_version", APP_VERSION)
        if (last and self.show_whats_new
                and self._version_tuple(APP_VERSION) > self._version_tuple(last)):
            self._log("Updated from " + last + " to " + APP_VERSION + " - showing what's new.")
            self._show_whats_new(last)

    def _show_whats_new(self, since):
        # since=None (Help menu): the five newest versions.
        try:
            with open(resource_path("CHANGELOG.txt"), encoding="utf-8") as handle:
                text = handle.read()
        except OSError:
            text = ""
        entries = m365_update.changelog_since(text, since or "0", APP_VERSION)
        if since is None:
            entries = entries[:5]
        win = tk.Toplevel(self)
        win.title(APP_NAME + " - What's new" + (" since " + since if since else ""))
        win.transient(self)
        win.geometry("820x560")
        box = scrolledtext.ScrolledText(win, wrap="word", width=100, height=30)
        box.pack(fill="both", expand=True, padx=8, pady=(8, 4))
        box.insert("1.0", m365_update.format_whats_new(entries) if entries else
                   "The list of changes is not available in this copy. See the "
                   "Releases page for every version's notes.")
        box.configure(state="disabled")
        buttons = ttk.Frame(win)
        buttons.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Button(buttons, text="All releases on GitHub",
                   command=lambda: webbrowser.open(UPDATE_RELEASES_URL)).pack(side="left")
        ttk.Button(buttons, text="Close", command=win.destroy).pack(side="right")
        ttk.Checkbutton(buttons, text="Show this after every update",
                        variable=self.whats_new_var,
                        command=self._toggle_whats_new).pack(side="right", padx=(0, 12))

    def _version_tuple(self, text):
        # "0.10" > "0.9": compare versions as numbers, not text.
        parts = []
        for piece in (text or "").strip().lstrip("vV").split("."):
            digits = "".join(ch for ch in piece if ch.isdigit())
            parts.append(int(digits) if digits else 0)
        return tuple(parts) if parts else (0,)

    def _check_updates_async(self, auto):
        # On a background thread so a slow network never freezes the window.
        # auto=True is the silent startup check (says nothing unless there is
        # an update); False is the menu item (always answers).
        if self._update_in_progress:
            return
        threading.Thread(target=self._check_updates_worker, args=(auto,), daemon=True).start()

    def _check_updates_worker(self, auto):
        tag, err = "", ""
        try:
            request = urllib.request.Request(
                UPDATE_API_URL, headers={"User-Agent": "M365GUI-Updater",
                                         "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(request, timeout=12) as response:
                data = json.loads(response.read().decode("utf-8"))
            tag = str(data.get("tag_name", "")).strip()
            if not tag:
                err = "GitHub did not return a release tag."
        except Exception as exc:
            err = str(exc)
        self.output_queue.put(lambda: self._on_update_check_result(tag, err, auto))

    def _on_update_check_result(self, tag, err, auto):
        if err or not tag:
            if not auto:
                messagebox.showwarning(APP_NAME + " - Update check",
                                       "Could not check for updates:\n" + (err or "unknown error"))
            self._log("Update check failed: " + (err or "no tag"))
            return
        if self._version_tuple(tag) > self._version_tuple(APP_VERSION):
            # v0.19: 'Install updates automatically' - no question where none
            # is needed; otherwise (and for the menu's manual check) ask.
            if auto and getattr(self, "auto_install_updates", False):
                why = self._silent_update_blocker(tag)
                if not why:
                    self._silent_self_update(tag)
                    return
                self._log("Automatic update to " + tag + " needs a question: " + why)
            self._prompt_update(tag)
        else:
            self._log("Update check: up to date (" + APP_VERSION + ").")
            if not auto:
                messagebox.showinfo(APP_NAME + " - Update check",
                                    "You are on the latest version (" + APP_VERSION + ").")

    def _prompt_update(self, tag):
        # M365GUI never updates without this explicit yes.
        self._log("Update available: " + APP_VERSION + " -> " + tag)
        if messagebox.askyesno(
                APP_NAME + " - Update available",
                "A newer version of " + APP_NAME + " is available.\n\n"
                "    Installed: " + APP_VERSION + "\n    Latest:    " + tag + "\n\n"
                "Update now? " + APP_NAME + " will close, update itself, and reopen "
                "when it is done."):
            self._do_self_update(tag)

    def _do_self_update(self, tag):
        # Windows: the bundled updatem365gui.ps1 (Setup.exe install -> re-runs
        # the new Setup.exe, elevated; portable copy -> the zip). macOS /
        # Linux: m365_update. Both only install a download whose SHA-256
        # matches the release notes.
        if self._update_in_progress or self.running_proc is not None:
            if self.running_proc is not None:
                messagebox.showinfo(APP_NAME, "A command is running - update after it finishes.")
            return
        if sys.platform != "win32":
            self._self_update_posix(tag)
            return
        appdir = app_dir()
        updater = os.path.join(appdir, "updatem365gui.ps1")
        if not getattr(sys, "frozen", False) or not os.path.isfile(updater):
            webbrowser.open(UPDATE_RELEASES_URL)
            messagebox.showinfo(APP_NAME, "This copy cannot update itself (it runs from "
                                "source, or the updater is missing), so the Releases "
                                "page has been opened in your browser instead.")
            return
        # Is THIS copy the registered Setup.exe install? Decided from the
        # registry (an admin can often write to Program Files, so a write
        # test would wrongly call it portable).
        reg = registry_exe_install()
        installed = bool(reg and _same_path(appdir, reg.get("location", "")))
        try:
            if installed:
                # Elevated (UAC) so it can re-run Setup.exe; the installer's
                # /CLOSEAPPLICATIONS closes this window itself.
                import ctypes
                params = ('-ExecutionPolicy Bypass -NoProfile -File "' + updater
                          + '" -InstallType exe -Launch')
                rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", "powershell.exe",
                                                         params, None, 1)
                if int(rc) <= 32:
                    messagebox.showwarning(
                        APP_NAME, "The update needs administrator approval and it was "
                        "not granted, so nothing was changed. Try again and choose Yes "
                        "at the Windows prompt, or update by hand from:\n" + UPDATE_RELEASES_URL)
                    return
            else:
                # Portable copy: the updater waits for this window to close,
                # then replaces the files (keeping m365gui.ini and Logs).
                inner = ("Start-Sleep -Seconds 3; & '" + updater.replace("'", "''")
                         + "' -InstallType zip -InstallRoot '" + appdir.replace("'", "''")
                         + "' -Launch")
                subprocess.Popen(["powershell", "-ExecutionPolicy", "Bypass", "-NoProfile",
                                  "-Command", inner],
                                 creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
                                 | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        except Exception as exc:
            messagebox.showerror(APP_NAME, "Could not start the updater:\n" + str(exc)
                                 + "\n\nYou can update by hand from:\n" + UPDATE_RELEASES_URL)
            return
        self._update_in_progress = True
        self._log("Self-update launched (" + APP_VERSION + " -> " + tag
                  + (", installer" if installed else ", portable") + ").")
        self.destroy()

    def _self_update_posix(self, tag):
        # macOS / Linux: how was THIS copy installed? Then download + verify
        # the matching release file on a background thread.
        import platform
        kind, target = m365_update.install_kind(
            platform.system(), sys.executable, getattr(sys, "frozen", False),
            lambda path: os.access(path, os.W_OK))
        if kind in ("source", "unknown"):
            webbrowser.open(UPDATE_RELEASES_URL)
            messagebox.showinfo(APP_NAME, (
                "This copy is running from source code" if kind == "source" else
                "M365GUI cannot replace itself here (its folder is not writable by "
                "your account)") + ", so the Releases page has been opened in your "
                "browser instead.")
            return
        tool = None
        if kind == "linux-package":
            tool = next((t for t in ("apt", "dnf", "yum", "zypper") if shutil.which(t)), "rpm")
        name = m365_update.asset_name(kind, tag, tool)
        self._update_in_progress = True
        self._append_output("\n===== UPDATING TO " + tag + " =====\nDownloading " + name + " ...\n")
        threading.Thread(target=self._posix_update_worker,
                         args=(tag, kind, target, name, tool), daemon=True).start()

    def _posix_update_worker(self, tag, kind, target, name, tool):
        # OFF the UI thread: download, check the SHA-256 against the release
        # notes, unpack, write the swap script. Nothing M365GUI runs from is
        # touched here - the script does that after M365GUI closes.
        say = self.output_queue.put
        try:
            request = urllib.request.Request(
                UPDATE_API_URL, headers={"User-Agent": "M365GUI-Updater",
                                         "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(request, timeout=20) as response:
                data = json.loads(response.read().decode("utf-8"))
            if str(data.get("tag_name", "")).strip() != tag:
                raise RuntimeError("the latest release changed while updating - please try again")
            want = m365_update.published_sha256(data.get("body", ""), name)
            if not want:
                raise RuntimeError("the release notes do not list a SHA-256 for " + name
                                   + " yet (they are added right after each build) - "
                                   "please try again later")
            url = next((a.get("browser_download_url") for a in data.get("assets", [])
                        if a.get("name") == name), None)
            if not url:
                raise RuntimeError(name + " is not attached to release " + tag)
            if kind == "linux-package":
                work = None
                folder = os.path.join(os.path.expanduser("~"), "Downloads")
                os.makedirs(folder, exist_ok=True)
                path = os.path.join(folder, name)
            else:
                work = tempfile.mkdtemp(prefix="m365gui-update-")
                path = os.path.join(work, name)
            digest = hashlib.sha256()
            with urllib.request.urlopen(urllib.request.Request(
                    url, headers={"User-Agent": "M365GUI-Updater"}), timeout=60) as resp, \
                    open(path, "wb") as out:
                size = int(resp.headers.get("Content-Length") or 0)
                done, shown = 0, 0
                while True:
                    chunk = resp.read(1024 * 256)
                    if not chunk:
                        break
                    out.write(chunk)
                    digest.update(chunk)
                    done += len(chunk)
                    if size and done * 10 // size > shown:
                        shown = done * 10 // size
                        say("  %d%%\n" % (shown * 10))
            if digest.hexdigest().upper() != want:
                os.remove(path)
                raise RuntimeError("the download does NOT match the SHA-256 in the "
                                   "release notes, so it was deleted")
            say("SHA-256 matches the release notes.\n")
            if kind == "linux-package":
                self.output_queue.put(lambda: self._posix_update_package_done(tool, path))
                return
            new_root = os.path.join(work, "new")
            os.makedirs(new_root)
            log = os.path.join(LOG_DIR, "m365gui-update.log")
            if kind == "mac-app":
                # ditto (Apple's tool) keeps the app's links and signature.
                if subprocess.run(["ditto", "-x", "-k", path, new_root]).returncode:
                    raise RuntimeError("could not unpack " + name)
                new_item = next((os.path.join(dirpath, d)
                                 for dirpath, dirs, _files in os.walk(new_root)
                                 for d in dirs if d == "M365GUI.app"), None)
                if not new_item:
                    raise RuntimeError(name + " does not contain M365GUI.app")
                script = m365_update.mac_update_script(
                    os.getpid(), target, new_item, app_dir(), DATA_DIR, work, log, APP_VERSION)
            else:
                m365_update.safe_extract_tar(path, new_root)
                new_item = os.path.join(new_root, "M365GUI")
                if not os.path.isfile(os.path.join(new_item, "M365GUI")):
                    raise RuntimeError(name + " does not contain M365GUI/M365GUI")
                script = m365_update.linux_update_script(
                    os.getpid(), target, new_item, work, log, APP_VERSION)
            script_path = os.path.join(work, "update.sh")
            with open(script_path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(script)
            os.chmod(script_path, 0o700)
            self.output_queue.put(lambda: self._posix_update_launch(script_path, tag))
        except Exception as exc:
            message = str(exc)
            self.output_queue.put(lambda: self._posix_update_failed(message))

    def _posix_update_launch(self, script_path, tag):
        # The swap script runs in its own session (it outlives M365GUI).
        self._log("Self-update launched (" + APP_VERSION + " -> " + tag + ", "
                  + sys.platform + ").")
        subprocess.Popen(["/bin/bash", script_path], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, close_fds=True)
        self.destroy()

    def _posix_update_failed(self, message):
        self._update_in_progress = False
        self._log("Self-update failed: " + message)
        if messagebox.askyesno(APP_NAME + " - Update", "The update did not run - " + message
                               + ".\n\nNothing was changed. Open the Releases page to "
                               "download it yourself?"):
            webbrowser.open(UPDATE_RELEASES_URL)

    def _posix_update_package_done(self, tool, path):
        # .deb / .rpm installs live in /opt (root-owned): M365GUI never asks
        # for root itself - it hands the admin the one command to run.
        self._update_in_progress = False
        command = m365_update.package_command(tool, path)
        self.clipboard_clear()
        self.clipboard_append(command)
        self._append_output("Downloaded and verified: " + path + "\nInstall it with "
                            "(copied to the clipboard):\n  " + command + "\n")
        messagebox.showinfo(
            APP_NAME + " - Update downloaded",
            "The new version was downloaded and its SHA-256 matches the release notes:\n"
            + path + "\n\nThis copy was installed as a package, so installing needs your "
            "password. In a terminal, run (already copied to the clipboard):\n\n"
            + command + "\n\nThen reopen M365GUI.")


if __name__ == "__main__":
    M365Gui().mainloop()
