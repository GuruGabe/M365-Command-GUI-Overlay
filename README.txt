================================================================================
  M365GUI - A GRAPHICAL FRONT-END FOR THE CLI FOR MICROSOFT 365
  Author: Gabriel Clifton
================================================================================

1. WHAT THIS PROGRAM DOES
   M365GUI is a point-and-click front end for the CLI for Microsoft 365 (the
   "m365" command), the command-line tool for Microsoft 365 and Microsoft Entra
   ID administration (https://pnp.github.io/cli-microsoft365/). It presents 263
   admin tasks as fill-in forms across 14 sections (v0.32): OneDrive, Users (Entra ID),
   Groups, Licenses, Teams / M365 Groups, SharePoint, Roles and admin units,
   Service health and security, Outlook, Planner, Reports, Security, Power
   Platform and Diagnostics
   - plus a Custom-command mode for any m365 command.

   For every task M365GUI:
     - Builds the exact m365 command from your form entries
     - Shows it in an editable preview BEFORE anything runs
     - Runs it through YOUR m365 CLI and streams the output live
     - Requires confirmation for destructive actions
     - Logs everything to a session log file
   And (v0.6, as GAMGUI): a Search box, Favorites and Recent, "Signed in as",
   Pick... lists for users and groups, Save results to a CSV / JSON file, Run
   for each CSV row (record in Logs\Bulk_*.csv), Save as script (.ps1 / .sh),
   and removal of pasted curly quotes / invisible characters in address and
   ID boxes. Favorites and Recent are kept in m365gui_tasklists.json in the
   settings folder.
   And (v0.12, as GAMGUI's Set up GAM): Settings > Set up the CLI (install /
   sign in)... - 1 Node.js (winget on Windows; the download page on macOS /
   Linux), 2 the CLI (npm install -g @pnp/cli-microsoft365), 3 the CLI's app
   in your tenant (m365 setup), 4 sign in (web browser or a code). Steps 3-4
   and winget open their own terminal window. It opens by itself only when
   needed: no CLI, no Node.js, nobody signed in, or (asked once per session)
   a command that failed because of the sign-in. The browser version has a
   Set up the CLI... button: Install the CLI and Sign in with a code run on
   the server; Node.js, 'm365 setup' and the browser sign-in are shown as
   commands to paste into a terminal on the server.
   Settings > Dark mode (v0.12, as GAMGUI): a soft dark gray, saved as
   dark_mode in m365gui.ini.
   And (v0.11, as GAMGUI's Section dropdown): a Connection list at the top.
   Every account or tenant the CLI is signed in with is a saved connection;
   choosing one runs 'm365 connection use', so every later command runs as
   that account. It cannot be switched while a task is running. Diagnostics
   has the matching tasks: list / switch / rename / remove connections, sign
   in another account (code or web browser) and sign out.

   M365GUI is the Microsoft-world counterpart to GAMGUI (for Google Workspace).
   It holds no credentials of its own; all authority comes from your existing
   m365 sign-in.

2. REQUIREMENTS
   - Windows 10/11, macOS or Linux (installers for all three since v0.5).
     From source: any OS with Python 3.10+ and tkinter.
   - The CLI for Microsoft 365 installed and signed in:
       npm install -g @pnp/cli-microsoft365
       m365 login
   - Node.js (the CLI runs on Node).
   - Some tasks need extra Microsoft Graph permissions and/or an Entra ID P1/P2
     tenant (noted in the task description).

3. HOW TO RUN IT
   FOR NON-TECHNICAL USERS: see HOW-TO-GUIDE.txt for a plain-English
   walkthrough.

   INSTALLERS (v0.5) - from the Releases page on GitHub:
     Windows  M365GUI-<version>-Setup.exe   installs to Program Files (admin),
              Start Menu + desktop shortcuts, Add/Remove Programs entry,
              registry HKLM\SOFTWARE\M365GUI (Version, InstallLocation).
     macOS    M365GUI-<version>.dmg         drag M365GUI to Applications.
     Linux    m365gui_<version>_amd64.deb   sudo apt install ./m365gui_*.deb
              m365gui-<version>-1.x86_64.rpm  sudo dnf install ./m365gui-*.rpm
              (installs to /opt/M365GUI, command 'm365gui', menu entry)
     The SHA-256 of every file is in the release notes.
   PORTABLE - M365GUI-<version>-Windows.zip / -macOS.zip / -Linux.tar.gz:
     a. M365GUI ships as a FOLDER (M365GUI\ containing M365GUI.exe and an
        _internal\ folder). Keep the folder together.
     b. Launch M365GUI\M365GUI.exe.
   Either way: m365 is found automatically if it is on the PATH (or in npm's
   usual folders). If not, click "Locate m365..." (top right); the choice is
   saved in m365gui.ini.

   ON WINDOWS, USE THE INSTALLER (Setup.exe) - WHY
     A program is only as safe as the folder it runs from. C:\Program Files
     can be changed only by administrators. A folder made at the top of C:
     (C:\M365GUI, C:\Tools...) gives every signed-in user (Authenticated
     Users) permission to change it, and a network share can be changed by
     anyone who can write to the share.
     M365GUI runs the CLI, which signs in to Microsoft 365 as YOU - usually
     an administrator. Anyone who can change the folder M365GUI, the CLI or
     Node.js runs from can replace the program, or add a file it loads at
     start (a portable copy loads Python from its _internal\ folder).
     Nothing looks different; the next time an administrator starts it,
     their code runs with that administrator's Windows rights and Microsoft
     365 sign-in.
     The installer also: keeps each person's settings and logs in their own
     %LOCALAPPDATA%\M365GUI; updates by re-running the new Setup.exe (checked
     against the release's SHA-256, one administrator prompt); uninstalls
     from Add/Remove Programs. Since 0.27 an elevated update starts only the
     Program Files copy, never a portable one.
     Portable is still fine in a folder only you can change (your profile, a
     USB drive you keep). The CLI: npm install -g uses %APPDATA%\npm (your
     profile) by default; Node.js's installer uses C:\Program Files\nodejs.

   THE FOLDER WARNING (0.29, Windows)
     A moment after it starts, M365GUI checks whether other people can change
     the folder M365GUI, the m365 CLI or Node.js runs from (it only READS the
     permissions). If they can, a window names the folder and the group:
       How to fix...        two ways: install it in Program Files (Setup.exe;
                            the CLI in npm's default folder; Node.js with its
                            installer), or keep the folder and secure it -
                            five icacls commands for a Command Prompt opened
                            with "Run as administrator" ("Copy the commands").
       Remind me next time  closes the window.
       Don't warn me about these folders
                            accept the risk for these folders (m365gui.ini
                            folder_warning_ignore); a different folder still
                            warns.
     Help > Warn at startup about folders other people can change: on/off for
     good (m365gui.ini folder_warning). Help > Check for folders other people
     can change...: check any time. After securing a folder, anything that
     writes into it (a portable copy's updater, npm updating a CLI there)
     needs "Run as administrator". The browser version shows a banner.
   UPDATES: M365GUI checks GitHub for a newer version when it starts (Help >
   Check for updates at startup) and asks first. It installs a download only
   if its SHA-256 matches the release notes. Windows: an installed copy
   re-runs the new Setup.exe (administrator approval needed); a portable copy
   is replaced by updatem365gui.ps1, keeping m365gui.ini and Logs. Help >
   What's new lists the changes. The updater logs to M365GUI-Update.log in the
   Logs folder M365GUI itself uses (the portable folder, or
   %LOCALAPPDATA%\M365GUI\Logs for the installed copy). Run as administrator,
   it only ever reopens the installed (Program Files) copy - never a portable
   copy that other users could have changed.
   NO QUESTION (v0.19): Help > Install updates automatically (off by
   default) installs an update found at startup straight away - M365GUI
   closes, updates and reopens by itself (on Windows the updater runs
   hidden). It still asks for an installed (Setup.exe) copy (administrator
   approval), a Linux .deb / .rpm (sudo), a copy run from source, or while a
   command is running. If an automatic update does not finish, the old copy
   reopens, M365GUI says so once, and it asks before trying that version
   again.
   From source:
     a. Install Python 3.10+.
     b. python M365GUI.py
   Building the app yourself (Windows):
     a. py -m pip install pyinstaller
     b. Run Build-EXE.bat (runs extract_tcl.py, then builds one-folder).
     c. Result is dist\M365GUI\ - copy the whole folder.

4. WHAT IT CHANGES / SIDE EFFECTS
   M365GUI itself only writes m365gui.ini and log files (next to the app for
   a portable copy; for an installed copy in %LOCALAPPDATA%\M365GUI,
   ~/Library/Application Support/M365GUI or ~/.local/share/M365GUI). The
   update check reads GitHub's public release list (no account, no token). The m365 commands you
   run change whatever they say they change - the preview shows the exact
   command first. Tasks marked DESTRUCTIVE (delete user/group, remove member,
   remove license, sign out, remove all guests) pop a confirmation showing the
   full command. The "Remove ALL guest users" task lists everything and makes
   you type DELETE before removing anything.

   STAFF HAND-OFF (Users, v0.8) and COMPROMISED ACCOUNT RESPONSE (Security,
   v0.8): see README.md "Guided workflows". Each asks once before changing
   anything and keeps a record folder in Records\ (settings folder):
   hand-off = user.json, groups-before.json, licenses-before.json,
   onedrive-copy.csv, steps.csv; incident = user.json, signins.json,
   mfa-methods.json, groups.json, licenses.json, steps.csv, NEXT-STEPS.txt.
   These hold personal data - keep them with the hand-over / incident record
   and delete them when no longer needed. A new password is NEVER written to
   any of them or to the log.

   WHO HOLDS ADMIN ROLES (Roles and admin units, v0.13): read-only - asks
   nothing and changes nothing. Lists every person and app with a Microsoft
   Entra admin role, by role, with notes (too many / too few Global
   Administrators, an account with 10+ roles, a blocked account that still
   holds a role) and saves admin-roles.csv in a Records\AdminRoles_... folder.
   Works without Entra ID P2. Needs RoleManagement.Read.Directory or
   Directory.Read.All. The CSV names admins - delete it when done.
   Since v0.14 it also reads each person's MFA registration and points out
   anyone with a role who has NO MFA method registered (Global
   Administrators first), and anyone with a role who has not signed in for
   the days you choose (90 by default) or never. Those checks need
   AuditLog.Read.All and Entra ID P1 or P2; if they cannot be read, a NOTE
   says so and the rest still runs.

   CONDITIONAL ACCESS REVIEW (Security, v0.14): read-only - asks nothing
   and changes nothing. Describes every Conditional Access policy in plain
   words (what it requires, who it applies to, who is excluded - by name)
   and adds notes when no policy that is ON requires MFA for everyone or
   for Global Administrators on all apps, when nothing blocks legacy
   authentication, and for every account or group excluded from MFA /
   block policies that are ON. Saves conditional-access.csv in a
   Records\ConditionalAccess_... folder. Needs Policy.Read.All.

   POWER AUTOMATE FLOWS AND POWER APPS REVIEW (Power Platform, v0.16):
   read-only - asks nothing and changes nothing. Every flow and app in
   every Power Platform environment, read as an administrator: who made
   it, whether it is on, when it last changed and each flow's trigger and
   connectors in plain words. Points out flows and apps made by a guest or
   by a deleted account, ones that can send data outside Microsoft 365
   (Gmail, Google Drive, Dropbox, FTP...), flows that call web addresses
   or start when someone calls theirs, and suspended flows. 'List the
   flows only' is faster in a big tenant (connectors are then not
   checked). Saves power-platform.csv in a Records\PowerPlatform_...
   folder. Needs a Power Platform or Global administrator.

   TEAM SETTINGS REVIEW (Teams / M365 Groups, v0.15): read-only - asks
   nothing and changes nothing. One Team (type or Pick... its name), or
   every Team when the box is left blank: who can find and join it,
   whether it is archived, how many owners, members and guests it has, and
   its guest, member, messaging and fun settings in plain words. Points
   out a Team with no owner, a public Team, guests, and guests who can
   create, edit or delete channels. Saves team-settings.csv in a
   Records\TeamSettings_... folder.

   FILES SHARED BY LINK IN A FOLDER (SharePoint, v0.14): read-only - asks
   nothing and changes nothing. Checks every file in one folder of a site
   or OneDrive (and its subfolders, if chosen) for sharing links - by
   default only 'anyone with the link' links - and points out links that
   let anyone EDIT and links that never expire. Saves shared-links.csv in
   a Records\SharedLinks_... folder. The link addresses are never shown
   or saved. One check per file (up to 2,000 per run), so a big library
   takes a while; Stop ends it after the current file.

   REMOVE SHARING LINKS FROM THE FILES IN A FOLDER (SharePoint, v0.31):
   runs the check above and saves its list (shared-links.csv), then ASKS.
   Nothing is removed on No. On Yes it removes the links from each file -
   by default only 'anyone with the link' links - and reads each file again
   (links-removed.csv lists every file and the result). The files are never
   touched. A removed link cannot be put back; a new one has to be made and
   sent. A link that is STILL THERE usually belongs to the folder the file is
   in: use "Remove 'anyone' links from a folder". Needs edit access to the
   site.

   TEAM SETTINGS TASKS (Teams / M365 Groups, v0.31): what guests and members
   can do, message settings, GIFs / stickers / memes, private or public.
   Pick... finds the Team by name and fills in its ID. A box left blank
   stays as it is.

   MOVE A USER'S ONEDRIVE FILES TO A TEAM OR SHAREPOINT SITE (OneDrive
   section, v0.15): the Microsoft version of a Google Shared Drive is a
   Team's (SharePoint site's) document library. Fill in the person and
   EITHER a Team OR a site address (and library, default Documents).
     - First: a record of who has access to every item shared on its own
       (sharing-before.csv in Records\MoveToSite_...) - sharing does not
       carry over to another site, so check it after the move.
     - Then it shows the file count and size and ASKS. Nothing moves on No.
     - Everything MOVES (leaves the OneDrive) into a new folder, default
       'Files from <name> MM-DD-YYYY'; same-name files are renamed.
     - Afterwards it counts the files that arrived (moved.csv lists each
       item) and takes back the temporary site access it added.

   COPY A USER'S ONEDRIVE FILES TO ANOTHER USER (OneDrive section, v0.4):
     - Copies EVERYTHING in the From user's OneDrive into a new folder in the
       To user's OneDrive (default name 'Files from <name> MM-DD-YYYY').
       Nothing is removed from the From user. A file with the same name is
       renamed (Report1.docx), never overwritten.
     - To read and write both OneDrives, the signed-in admin is made a site
       collection admin of each (SharePoint admin center). Afterwards M365GUI
       removes ONLY the access it added, unless 'Keep my access to both
       OneDrives' was chosen.
     - It shows the number of files and their size and asks once (Yes/No)
       before copying anything. Stop ends it after the current item; the
       temporary access is still removed.

5. LOG FILES
   Logs\M365GUI_MM-DD-YYYY_HH-MM-SS.log in the settings folder - one per session,
   with every command and its output (since v0.9 a password value shows as
   ******** in the log - before 0.9 it was written as typed: delete older
   logs if passwords were set with M365GUI). Logs can include user/tenant details;
   keep or purge per your retention practice.
   Logs\OneDrive-Copy_<name>_MM-DD-YYYY_HH-MM-SS.csv - one per OneDrive copy:
   every item copied (type, source path, copied / FAILED, detail). File and
   folder names of the leaver's OneDrive are in it - keep it with the
   hand-over records and delete it when no longer needed.

6. TROUBLESHOOTING
   "m365 (not found)"        - Click Locate m365, or install the CLI on PATH.
   "Error: [object Object]"  - m365 is hiding a real error. Re-run the command
                               in Custom command with --debug to see the actual
                               message (often a missing Graph permission or a
                               premium-license requirement).
   "not signed in"           - Run "m365 login" in a terminal.
   "the CLI is missing a part it needs to sign in" / "Cannot find package
   '@azure/msal-node-extensions'"
                             - CLI 12.1 needs that optional npm package to keep
                               your sign-in; npm leaves it out without an error
                               when its install step is blocked (for example by
                               AppLocker script rules when npm ran without
                               administrator rights). Open a Command Prompt AS
                               ADMINISTRATOR, run
                               npm install -g @pnp/cli-microsoft365
                               then sign in again. Signing in alone cannot fix it.
   "Node.js is not ready - no version chosen in nvm"
                             - nvm (a Node.js version manager) has no Node.js
                               version chosen. In a terminal run
                               "nvm install <version>", then
                               "nvm use <version>" - or install Node.js
                               (Settings > Set up the CLI).
   After updating the CLI to 12.0: "Signed in as: (no answer ...)", or a
   Microsoft sign-in page opens in the browser by itself
                             - CLI 12 keeps its sign-in in the computer's own
                               credential store and does not take over the
                               old one: sign in once more (Settings > Set up
                               the CLI).
   CLI 12: a Teams task given a team NAME fails with an access error
                             - CLI 12 looks a team up by name through
                               Microsoft Teams, which needs the Graph
                               permission Team.ReadBasic.All on the CLI's app.
                               Add it and consent, or give the team's id.
   SharePoint / OneDrive tasks fail with {"error":{"error":"invalid_request"}}
                             - the CLI is signed in through the Azure CLI's
                               app, which SharePoint refuses. Run "m365 setup"
                               once in a terminal: create a new app
                               registration (a Global administrator approves
                               it), full permission set, scripting use; then
                               "m365 login" again.
   OneDrive copy: "Could not read who can manage ..."
                             - you need the SharePoint administrator or Global
                               administrator role (and the fix above).
   Window won't start        - Keep M365GUI.exe with its _internal folder.
   Build error _tcl_data     - Run extract_tcl.py before PyInstaller, or use
                               Build-EXE.bat.

7. KNOWN LIMITATIONS
   - The built-in forms cover everyday Entra/M365 tasks, not every m365
     command - that is what Custom command mode is for.
   - No mail forwarding or shared mailbox tasks: the CLI has no commands for
     them. The Outlook section covers automatic replies, calendars, mail
     folders and rooms.
   - Commands are executed as an editable preview; treat it like a terminal.
   - English only.
================================================================================
