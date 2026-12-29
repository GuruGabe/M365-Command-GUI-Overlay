# M365GUI

**A friendly, point-and-click window for the [CLI for Microsoft 365](https://pnp.github.io/cli-microsoft365/) -
the free tool that lets you manage Microsoft 365 and Microsoft Entra ID (users,
groups, licenses, Teams, SharePoint) faster than clicking through the admin
portals.**

M365GUI turns common admin tasks into simple fill-in-the-blank forms, shows you
the exact command it will run **before** it runs, and prints the results in the
window. You get the CLI's power without memorizing any commands. It is the
Microsoft-world counterpart to [GAMGUI](https://github.com/GuruGabe/GAM-GUI-Overlay)
(which does the same for Google Workspace / GAM).

![License](https://img.shields.io/badge/license-Apache--2.0-blue)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-informational)
![Python](https://img.shields.io/badge/python-3.10%2B-green)
![Dependencies](https://img.shields.io/badge/dependencies-none%20(standard%20library)-brightgreen)

**Manual:** [read it online](https://github.com/GuruGabe/M365-Command-GUI-Overlay/wiki) or [download it as a PDF](https://github.com/GuruGabe/M365-Command-GUI-Overlay/wiki/M365GUI-Manual.pdf) -
installation, every window, step-by-step guides and every task explained. In the program: **Help > Manual**.

![M365GUI main window](screenshot.png)

---

## New here? Start with this

**What is Microsoft 365 / Entra administration?** If your organization uses
Microsoft 365 (Outlook, Teams, SharePoint, OneDrive) and Microsoft Entra ID
(formerly Azure AD) for accounts, an administrator manages all of it - users,
groups, licenses, devices - from the Microsoft admin portals in a web browser.
That works, but doing the same thing for hundreds of people, one click at a
time, is slow.

**What is the CLI for Microsoft 365?** The
[CLI for Microsoft 365](https://pnp.github.io/cli-microsoft365/) (the `m365`
command) is a free, open-source, cross-platform tool that talks to Microsoft
365 and Entra ID and does those admin jobs in seconds. It is the Microsoft
equivalent of GAM for Google Workspace.

**The catch:** it's a *command-line* tool - you type commands like
`m365 entra user add --displayName "John Doe" --userName jdoe@contoso.com`.
That scares off a lot of people who would otherwise love what it can do.

**That's what M365GUI fixes.** It puts a normal windowed program on top of the
CLI. You pick a task, fill in a couple of boxes, and click **Run**. M365GUI
writes the correct command for you, shows it, runs it, and displays the result.

> [!IMPORTANT]
> **M365GUI does not replace the CLI - it drives it.** You still need the CLI
> for Microsoft 365 installed and signed in on the computer (a one-time setup,
> below). M365GUI stores no credentials of its own; it simply runs *your* `m365`.

---

## What can you actually do with it?

Real jobs M365GUI makes easy. Each links to the matching CLI documentation.

### Manage people (Entra ID users)
- **Onboard:** create an account with a display name, sign-in name, and
  password; set the usage location so it can be licensed.
- **Everyday help-desk:** reset a password, block/unblock sign-in, rename,
  look up a user, list all users or just guests.
- **Offboard:** delete an account, or restore one deleted by mistake (30-day
  recycle bin).
- **Clean up:** remove **all** guest accounts in one guided, confirm-first
  workflow.
- Docs: [entra user](https://pnp.github.io/cli-microsoft365/cmd/entra/user/user-list/)

### Groups
- **List** groups (all, or just Microsoft 365 / security groups), **view** a
  group's details, **create** and **delete** groups, and **add/remove members**.
- Docs: [entra group](https://pnp.github.io/cli-microsoft365/cmd/entra/group/group-list/)

### Licenses
- **See every license** your tenant owns (with used/total and each SKU id).
- **List all users** who have a specific license.
- **Assign** and **remove** licenses.
- Docs: [entra license list](https://pnp.github.io/cli-microsoft365/cmd/entra/license/license-list/)
  | [entra user license](https://pnp.github.io/cli-microsoft365/cmd/entra/user/user-license-add/)

### Teams & SharePoint
- **Add members to a Team**, **list SharePoint sites**, add a user to a
  SharePoint group.
- Docs: [Teams / M365 groups](https://pnp.github.io/cli-microsoft365/cmd/entra/m365group/m365group-user-add/)
  | [SharePoint](https://pnp.github.io/cli-microsoft365/cmd/spo/site/site-list/)

### OneDrive - when someone leaves
- **Move a user's OneDrive files to a Team or SharePoint site** (new in
  0.15): the Microsoft version of moving files to a Google Shared Drive - a
  Team's files live in its SharePoint library. Everything in one person's
  OneDrive MOVES into a new folder there (pick a Team, or type any site and
  library). First it saves who has access to every item shared on its own
  (`sharing-before.csv` - sharing does not carry over to another site), then
  shows the count and asks; afterwards it counts what arrived. Same-name
  files are renamed, never overwritten. Needs a SharePoint or Global
  administrator; temporary access to both sites is taken back afterwards.
- **Copy a user's OneDrive files to another user** (new in 0.4): everything in
  the leaver's OneDrive is copied into a new folder (*Files from jdoe
  MM-DD-YYYY*, or a name you choose) in the OneDrive of the person you name -
  usually their manager. It shows how many files and how much data before it
  starts, asks you once, then counts the files that arrived and saves a CSV
  record of every copy in the `Logs` folder.
- **Nothing is removed** from the original owner, and a file with the same
  name is renamed, never overwritten.
- You need to be a **SharePoint or Global administrator**. M365GUI makes you a
  site admin of both OneDrives for the copy and removes that again afterwards -
  only the access it added (or keep it, if you choose).
- **Find a user's OneDrive address** - empty means their OneDrive has never
  been set up.
- Docs: [spo folder copy](https://pnp.github.io/cli-microsoft365/cmd/spo/folder/folder-copy/)
  | [spo site admin add](https://pnp.github.io/cli-microsoft365/cmd/spo/site/site-admin-add/)

> [!NOTE]
> OneDrive and SharePoint commands need the CLI signed in with **its own Entra
> app** (`m365 setup`, recommended by the CLI since v10). Signed in through the
> Azure CLI's app, Microsoft Graph works but every SharePoint call fails with
> `invalid_request` (401). See [Troubleshooting](#troubleshooting).

### Guided workflows (0.8)
- **Staff hand-off - someone is leaving** (Users): saves a record of their
  groups and licenses, asks once, then - only the steps you set to Yes -
  blocks sign-in, signs them out, copies their OneDrive files to their manager
  (while the license still exists), sets an automatic reply, removes them from
  their groups and removes their licenses (No by default: the mailbox is
  deleted 30 days later).
- **Compromised account response** (Security): blocks sign-in, signs the
  account out everywhere, sets a new random password (shown once, in its own
  window - never in the output or a log), then saves evidence (sign-ins, MFA
  methods, groups, licenses) and `NEXT-STEPS.txt` for what only the admin
  centers can do (inbox rules, MFA methods, sent mail, app consents).
- **Who holds admin roles** (Roles and admin units, 0.13, read-only): every
  person and app with a Microsoft Entra admin role, by role (Global
  Administrators first), with notes on what is worth a second look - more
  than four or fewer than two Global Administrators, an account with ten or
  more roles, a blocked account that still holds a role. Saves
  `admin-roles.csv`. Works without Entra ID P2 (the CLI's `entra pim`
  commands need it): it reads Microsoft Graph's role assignments with
  `m365 request`. Needs RoleManagement.Read.Directory or Directory.Read.All.
  Since 0.14 it also points out anyone with a role who has **no MFA method
  registered** (Global Administrators first) and anyone who **has not signed
  in** for the days you choose (90 by default) or never, and adds MFA and
  last sign-in columns to the CSV - those checks need AuditLog.Read.All and
  Entra ID P1 or P2; without them the role list still runs.
- **Conditional Access review** (Security, 0.14, read-only): every
  Conditional Access policy in plain words - what it requires, who it
  applies to and who is excluded, by name - with notes when no policy that
  is ON requires MFA for everyone or for Global Administrators on all apps,
  when nothing blocks legacy authentication, and for every account or
  group excluded from MFA / block policies that are ON. Saves
  `conditional-access.csv`. Needs Policy.Read.All (and Entra ID P1 or P2).
- **Power Automate flows and Power Apps review** (Power Platform, 0.16,
  read-only): every flow and app in every environment, read as an
  administrator - who made it, whether it is on, when it last changed and
  each flow's trigger and connectors in plain words. Points out flows and
  apps made by a guest or a deleted account, ones that can send data
  outside Microsoft 365 (Gmail, Google Drive, Dropbox, FTP...), flows that
  call web addresses or start when someone calls theirs, and suspended
  flows. Saves `power-platform.csv`. Needs a Power Platform or Global
  administrator.
- **Team settings review** (Teams / M365 Groups, 0.15, read-only): one
  Team, or every Team when the box is left blank - who can find and join
  it, whether it is archived, how many owners, members and guests it has,
  and its guest, member, messaging and fun settings in plain words. Points
  out a Team with **no owner**, a public Team, guests, and guests who can
  create, edit or delete channels. Saves `team-settings.csv`.
- **Files shared by link in a folder** (SharePoint, 0.14, read-only): checks
  every file in one folder of a site or OneDrive (and its subfolders) for
  sharing links - by default only "anyone with the link" links - and points
  out the ones that allow editing or never expire. Saves `shared-links.csv`
  (file, kind of link, view / edit, expiry, password, who a specific-people
  link is for). The link addresses are never shown or saved. One check per
  file, so a big library takes a while (up to 2,000 files per run).
- **Remove sharing links from the files in a folder** (SharePoint, 0.31):
  runs the check above, saves its list, **asks**, then removes the links -
  by default only "anyone with the link" links - and checks each file
  again. Saves `links-removed.csv`. The files are never touched; a removed
  link cannot be put back.
- Records go to the **Records** folder in the settings folder.

### Security
- **Sign a user out everywhere** (revoke sessions) - first move on a
  compromised account - and view **sign-in activity**.
- Docs: [session revoke](https://pnp.github.io/cli-microsoft365/cmd/entra/user/user-session-revoke/)

There's also a **Custom command** box for anything not yet built into a form -
so you're never limited to the built-in tasks.

### Working faster (0.6 - as in GAMGUI)
- **Search** above the task list (any words from a task's name or
  description), **Favorites** (right-click a task) and **Recent** (the last 10
  tasks you ran) at the top of the list.
- **Signed in as** at the top: the account m365 uses (click to check again).
- **Settings > Set up the CLI (install / sign in)...** (0.12, like GAMGUI's
  Set up GAM): Node.js (winget on Windows, the download page elsewhere), the
  CLI (`npm install -g @pnp/cli-microsoft365`), the CLI's app in your tenant
  (`m365 setup`) and signing in (web browser or a code) - each step shows
  whether it is done. It opens by itself only when needed (no CLI, no
  Node.js, nobody signed in, or a command failed because of the sign-in).
  The browser version has a **Set up the CLI...** button at the top:
  **Install the CLI** and **Sign in with a code** run on the server (the code
  and web address appear in the output box); installing Node.js, `m365 setup`
  and the browser sign-in ask questions, so it shows their commands to paste
  into a terminal on the server.
- **Settings > Dark mode** (0.12, as in GAMGUI) - a soft dark gray,
  remembered for next time.
- **Connection** list next to it (0.11, like GAMGUI's Section dropdown): every
  account or tenant the CLI is signed in with is a saved connection - choose
  one and every command after that runs as it. Diagnostics has the matching
  tasks: list, switch, rename and remove connections, sign in another account
  (with a code or in the web browser) and sign out.
- **Pick...** next to user and group boxes - type the start of a name or
  address and choose. Users are searched in Microsoft 365 as you ask; groups
  load once per session.
- **Save results to** a CSV or JSON file for every task that lists things
  (the CLI writes the format; an error is shown, never saved into the file).
- **Run for each CSV row** - the open task once per row of a CSV file; each
  box takes a column or the form's value; test-run the first rows; a record of
  every row goes to `Logs`.
- **Save as script** - the previewed command as a PowerShell `.ps1` or bash
  `.sh` script. Values are passed exactly; Windows PowerShell 5.1 refuses a
  value containing a double quote (it would change it) - use PowerShell 7.
- **Pasted look-alike characters** (curly quotes, invisible zero-width
  spaces) in address and ID boxes are removed before the command is built.

---

## Get it running (the whole path, from zero)

### Step 1 - Install the CLI for Microsoft 365 (one time, required)
M365GUI needs the `m365` CLI installed and signed in. It runs on
[Node.js](https://nodejs.org):

```bash
npm install -g @pnp/cli-microsoft365
m365 login
```

Full guide: [Installing the CLI](https://pnp.github.io/cli-microsoft365/user-guide/installing-cli/)
and [signing in](https://pnp.github.io/cli-microsoft365/user-guide/connecting-microsoft-365/).
Some tasks (like sign-in activity) need extra Graph permissions and/or an Entra
ID P1/P2 tenant - the app notes these where they apply.

> Not sure it's working? Run `m365 status` and `m365 version`. If those succeed,
> you're ready for M365GUI.

### Step 2 - Get M365GUI (prebuilt - no building required)
Go to the **[Releases](../../releases/latest)** page. Every release has an
installer and a portable copy for each system (since 0.5). **On Windows, use the
installer** - [here is why](#why-the-installer-setupexe-is-the-safer-choice-on-windows):

| System | Installer | Portable (no install) |
|--------|-----------|-----------------------|
| Windows | **`M365GUI-<version>-Setup.exe`** - installs to Program Files, adds Start Menu and desktop shortcuts and an Add/Remove Programs entry (needs admin) | `M365GUI-<version>-Windows.zip` - unzip anywhere and run `M365GUI.exe` (keep the `_internal` folder next to it) |
| macOS | **`M365GUI-<version>.dmg`** - open it and drag M365GUI into Applications | `M365GUI-<version>-macOS.zip` |
| Linux | **`m365gui_<version>_amd64.deb`** (Debian/Ubuntu: `sudo apt install ./m365gui_*.deb`) or **`m365gui-<version>-1.x86_64.rpm`** (Fedora/RHEL: `sudo dnf install ./m365gui-*.rpm`) - installs to `/opt/M365GUI`, adds the `m365gui` command and a menu entry | `M365GUI-<version>-Linux.tar.gz` |

Each file's **SHA-256** is listed in the release notes.

- **Windows:** the app isn't code-signed, so Windows may warn about an
  unrecognized app; choose **More info -> Run anyway**.
- **macOS:** see [macOS Gatekeeper](#macos-gatekeeper) the first time.

**Updates:** M365GUI checks for a newer version when it starts (turn this off
in **Help**) and asks before doing anything. It downloads the new version,
**checks its SHA-256 against the release notes** - no match, no install - and
restarts itself. An installed Windows copy asks for administrator approval
(it re-runs the new Setup.exe); a portable copy keeps your `m365gui.ini` and
`Logs`. Linux .deb/.rpm installs get the verified package plus the one
command to install it. **Help > What's new** lists what changed.

**Where settings and logs go:** next to the app for a portable copy; for an
installed copy `%LOCALAPPDATA%\M365GUI` (Windows),
`~/Library/Application Support/M365GUI` (macOS) or
`~/.local/share/M365GUI` (Linux).

Prefer to build it yourself? See [Build from source](#build-from-source).

### Why the installer (Setup.exe) is the safer choice on Windows

**Use `M365GUI-<version>-Setup.exe` on Windows.** A program is only as safe as
the folder it runs from. `C:\Program Files` can be changed only by
administrators. Most other folders - especially a folder made at the top of `C:`
(such as `C:\M365GUI` or `C:\Tools`) or a network share - can be changed by
**every person who signs in to the computer**.

**Why that matters for M365GUI.** M365GUI runs the CLI for Microsoft 365, which
signs in to your tenant as **you** - usually a Microsoft 365 administrator. If
someone else can change the folder M365GUI, the CLI or Node.js runs from, they
can replace the program, or add a file it loads when it starts (a portable
M365GUI loads Python from the `_internal` folder next to it). Nothing looks
different. The next time you - or any other administrator - start it, their code
runs with **your** Windows rights and **your** Microsoft 365 sign-in. On a
shared or school computer the "someone" can be any signed-in account,
including a compromised one.

**Why a folder at the top of `C:` is open to everyone.** Windows lets every
signed-in user (*Authenticated Users*) make folders in `C:\`, and a folder made
there gives that whole group permission to **change** everything in it. A
network share is the same: whoever can write to it can change the program for
everyone who runs it from there.

| | Setup.exe (installed) | Portable zip |
|---|---|---|
| Where the program lives | `C:\Program Files\M365GUI` - only administrators can change it | wherever you unzip it - safe only in a folder only you can change |
| Settings and logs | each person's own `%LOCALAPPDATA%\M365GUI` | next to the program |
| Updates | re-runs the new Setup.exe (one administrator prompt), checked against the release's SHA-256 | replaces the files in place |
| Uninstall | Add/Remove Programs | delete the folder |

Since 0.27 an **elevated** update starts only the Program Files copy - never a
portable copy in a folder other people could have changed.

**Portable is still fine** in a folder only you can change, such as
`C:\Users\<you>\M365GUI`, or on a USB drive you keep - not in `C:\M365GUI`,
another folder made at the top of `C:`, or a shared network folder.

**The CLI and Node.js count too.** `npm install -g` puts the CLI in your own
profile (`%APPDATA%\npm`) by default, which only you can change, and Node.js's
installer uses `C:\Program Files\nodejs`. A CLI or Node.js copied into a shared
folder gets the same warning.

**M365GUI tells you (0.29).** On Windows M365GUI checks, a moment after it
starts, whether other people can change the folder **M365GUI**, the **m365
CLI** or **Node.js** runs from. If they can, a window names the folder and the
group (for example *Authenticated Users*):

- **How to fix...** shows two ways: install it in Program Files (Setup.exe; for
  the CLI, npm's default folder; for Node.js, its installer), **or** keep the
  folder and secure it yourself - five `icacls` commands to paste into a Command
  Prompt opened with *Run as administrator* (**Copy the commands** puts them on
  the clipboard). They make Administrators the owner, give SYSTEM and
  Administrators full control and everyone else read-and-run only. Afterwards
  anything that writes into that folder (a portable copy's updater, npm
  updating a CLI there) needs *Run as administrator*.
- **Remind me next time** closes the window.
- **Don't warn me about these folders** - you accept the risk for these folders;
  a different folder still warns.
- **Help > Warn at startup about folders other people can change** turns the
  warning off (or back on) for good; **Help > Check for folders other people
  can change...** checks any time.

M365GUI only *reads* folder permissions; it never changes them. The browser
version shows the same warning as a banner.

### Step 3 - First launch
- If the top of the window says `m365: (not found)`, click **Locate m365...**
  and point it at your `m365` program (M365GUI finds it automatically when it's
  on the PATH).
- **Try a safe one first:** open **Diagnostics -> Login status** and click
  **Run**. It only reads information - a perfect way to confirm everything works.

New, non-technical users: open **HOW-TO-GUIDE.txt** for a plain-English
walkthrough. **README.txt** is the full reference.

---

## The task list at a glance

| Category | What it's for | Docs |
|----------|---------------|------|
| Users (Entra ID) | List (all / members / guests), get (with manager), create, reset password, rename, job title / department / office, manager, usage location, block/unblock, groups and licenses of a user, invite a guest, check a password, MFA registration report, delete, recycle bin (restore, delete for good, empty), remove all guests | [entra user](https://pnp.github.io/cli-microsoft365/cmd/entra/user/user-list/) |
| Groups (Entra) | List, list by type (4 types), get info, create, rename / describe, list/add/remove members, make an owner, delete | [entra group](https://pnp.github.io/cli-microsoft365/cmd/entra/group/group-list/) |
| Licenses | View all SKUs, list users with a license, assign, remove | [entra license](https://pnp.github.io/cli-microsoft365/cmd/entra/license/license-list/) |
| Teams / M365 Groups | Microsoft 365 groups (with site address, without owners, info, members, roles, remove, deleted and restore, turn into a Team); Teams (list, a user's Teams, settings, Team settings review (guided, read-only), change what guests and members can do, message and GIF / sticker / meme settings, private or public, create, archive, unarchive, delete, apps installed in a Team, the Teams app catalog, a person's Teams apps); channels (list, add, delete, members) | [m365group](https://pnp.github.io/cli-microsoft365/cmd/entra/m365group/m365group-user-add/) |
| SharePoint | Files shared by link in a folder (guided, read-only); remove sharing links from the files in a folder (guided), from one file or one folder; list sites (all, team, communication, with OneDrives), site info, create team / communication site, delete, deleted and restore, site collection admins, lock / read-only, sharing setting, a site's recycle bin, external users, organization settings, add user to a site group; a site's SharePoint groups and their members, lists and libraries, files in a folder (with or without subfolders), sharing links on a file, who can open a file, hub sites; a site's owners / members / visitors, people and groups added to a site, permission levels, version history settings, earlier versions of a file, sharing links on a folder, pages, navigation links, items in a list, content types; API permissions approved for SharePoint and requests waiting for approval; apps in the app catalog, extensions and list buttons added for everyone, sites with their own app catalog, apps given access to a site, home sites, organization news sites | [spo](https://pnp.github.io/cli-microsoft365/cmd/spo/site/site-list/) |
| OneDrive | List every OneDrive, find a user's OneDrive address, copy a user's OneDrive files to another user, move a user's OneDrive files to a Team or SharePoint site | [spo folder copy](https://pnp.github.io/cli-microsoft365/cmd/spo/folder/folder-copy/) |
| Security | Conditional Access review (guided, read-only), compromised account response, sign out everywhere, sign-in activity, Microsoft Entra policies (guest invitations, security defaults, sign-in methods, Conditional Access...) | [session revoke](https://pnp.github.io/cli-microsoft365/cmd/entra/user/user-session-revoke/) |
| Power Platform | Environments; Power Automate flows and Power Apps review (guided, read-only); a flow's owners and run history, deleted flows, who can use a Power App; tenant settings, Copilot Studio agents, on-premises data gateways, custom connectors, management apps | [flow](https://pnp.github.io/cli-microsoft365/cmd/flow/flow-list/) \| [pa app](https://pnp.github.io/cli-microsoft365/cmd/pa/app/app-list/) |
| Diagnostics | Login status, CLI version, tenant id, organization details, saved connections (list, switch, rename, remove), sign in, sign out | [status](https://pnp.github.io/cli-microsoft365/cmd/status/) |
| Roles and admin units | Who holds admin roles (guided, read-only), admin roles, give someone a role, administrative units and their members (add, remove) | [roleassignment](https://pnp.github.io/cli-microsoft365/cmd/entra/roleassignment/roleassignment-add/) |
| Service health and security | Service health, current issues and those of the past year, message center, security alerts, organization info, enterprise apps and their permission grants, app-only permissions granted to an app, app registrations and the permissions they ask for, group settings, whether usage reports hide names, the pronouns setting, audit log search, retention and sensitivity labels | [serviceannouncement](https://pnp.github.io/cli-microsoft365/cmd/tenant/serviceannouncement/serviceannouncement-health-list/) |
| Outlook | Send an email, mailbox settings, a user's calendars, calendar events and mail folders, automatic replies (on, for dates, off), meeting rooms, room lists | [outlook](https://pnp.github.io/cli-microsoft365/cmd/outlook/mail/mail-send/) |
| Planner | A group's plans, a plan's tasks | [planner](https://pnp.github.io/cli-microsoft365/cmd/planner/plan/plan-list/) |
| Reports (usage) | Active users, Teams, OneDrive (per account and organization total), mail, which mail apps people use, mailboxes near their size limit, SharePoint (per site and per person), last activity of Microsoft 365 groups and Teams, 7 to 180 days; Office (Microsoft 365 Apps) activations per person, assigned vs activated, and by device type | [tenant report](https://pnp.github.io/cli-microsoft365/cmd/tenant/report/report-activeusercounts/) |

Plus a **Custom command** mode that accepts any `m365` command
([full command reference](https://pnp.github.io/cli-microsoft365/cmd/docs/)).

---

## Safety and security

M365GUI runs real commands against your live Microsoft 365 tenant. It's built to
be careful, but treat it with respect:

- **Run it from a folder only administrators (or you) can change (0.29).**
  Anyone who can change the folder M365GUI, the CLI or Node.js runs from can
  swap in their own program, which then runs with your Microsoft 365
  administrator sign-in. Use the Setup.exe install; M365GUI warns at startup
  when a folder is open to other people and shows how to fix it - see
  [Why the installer](#why-the-installer-setupexe-is-the-safer-choice-on-windows).

- **It can do whatever your `m365` can do.** M365GUI has no permissions of its
  own - give it to people you trust with that level of access, and think about
  who should have the destructive tasks (delete user/group, remove all guests,
  remove license).
- **You always see the command first,** and destructive tasks pop a
  confirmation. The "Remove all guests" workflow lists everything and makes you
  type **DELETE** before it removes anything.
- **No shell in between (0.4).** M365GUI starts Node with the CLI's own script
  directly. Before 0.4 it went through `cmd.exe` (`m365.cmd`), which treated
  `&` in a value - a folder named *Q&A*, a group named *Sales & Marketing* - as
  the start of another command.
- **Test in a non-production tenant first** when you're learning.
- **Logs can contain user and tenant details** - store and share accordingly.

---

## Browser version (0.9)

`m365_web.py` is M365GUI in a web browser - like GAMGUI's `gam_web.py` - for
a computer with no desktop (Azure Cloud Shell, a server over SSH) or for
anyone who prefers a browser. It has the same tasks, search, Favorites and
Recent, Pick... lists, guided workflows and Run for each CSV row (upload the
CSV); *Save results to* becomes a download.

```bash
python3 m365_web.py            # then open http://127.0.0.1:8080
PORT=8081 python3 m365_web.py  # another port
```

It runs from the source folder (it needs `M365GUI.py`, `m365_catalog.py` and
`m365_workflows.py` next to it) and uses the `m365` you are signed in to.

**Security:** it listens on this computer only (127.0.0.1); every request
needs a secret token that only its own page knows, so other web pages cannot
use it; it accepts JSON only and checks the Host name (DNS rebinding). The
server builds every command itself and refuses a destructive task the page
did not confirm. A remote machine: use SSH port forwarding
(`ssh -L 8080:127.0.0.1:8080 server`), or - when a proxy reaches it under
another name - list that name in `M365WEB_ALLOWED_HOSTS` (comma separated).

## Running and building from source (Windows, macOS, Linux)

M365GUI is a single Python file (`M365GUI.py`) using only the standard library
(tkinter), so it runs on all three platforms. You still need the CLI for
Microsoft 365 installed and signed in (see [Requirements](#requirements)) - it
runs on Node.js and is itself cross-platform.

### Run without building (simplest)

Requires Python 3.10+ **with tkinter**:

- **Windows** - tkinter is included with the python.org installer:
  ```bat
  py M365GUI.py
  ```
- **macOS** - the python.org installer includes tkinter. If you use Homebrew
  Python, add it first with `brew install python-tk`:
  ```bash
  python3 M365GUI.py
  ```
- **Linux** - install tkinter from your package manager, then run it:
  ```bash
  # Debian/Ubuntu:
  sudo apt install python3 python3-tk
  # Fedora/RHEL:
  sudo dnf install python3 python3-tkinter
  # Arch:
  sudo pacman -S tk
  python3 M365GUI.py
  ```

### Build a standalone app (PyInstaller)

Install PyInstaller once: `pip install pyinstaller` (or `pip3 install ...`).

- **Windows:**
  ```bat
  Build-EXE.bat
  ```
- **macOS / Linux:**
  ```bash
  chmod +x build-app.sh
  ./build-app.sh
  ```

Both scripts run `extract_tcl.py` and then PyInstaller in one-folder mode. The
result is `dist/M365GUI/` - copy the whole folder and keep it together (on macOS
you also get a `dist/M365GUI.app` bundle). Run `dist/M365GUI/M365GUI` (or the
`.app`).

Prefer the raw PyInstaller command?

```bash
# Python 3.13 or earlier (Tcl/Tk 8.6):
pyinstaller --onedir --windowed --name M365GUI M365GUI.py

# Python 3.14+ (Tcl/Tk 9): extract the Tcl data first, then bundle it.
python3 extract_tcl.py
pyinstaller --onedir --windowed --name M365GUI \
    --add-data "build_res/_tcl_data:_tcl_data" \
    --add-data "build_res/_tk_data:_tk_data" \
    M365GUI.py
```

macOS/Linux use a colon (`:`) in `--add-data`; Windows uses a semicolon (`;`).

### Why the extract step (Python 3.14+)

Tcl/Tk 9 stores its script library inside the Tcl shared library as a virtual
zip filesystem, which PyInstaller doesn't bundle on its own - without it the app
crashes at startup with `Tcl data directory _tcl_data not found`.
`extract_tcl.py` copies that library to disk (and drops the `.enc` encoding
tables, which some endpoint security blocks) so PyInstaller can bundle it. On
Python 3.13 or earlier you can skip it.

### macOS Gatekeeper

The app isn't code-signed, so macOS may block it on first launch. Right-click the
app and choose **Open**, or clear the quarantine flag:

```bash
xattr -dr com.apple.quarantine dist/M365GUI
```

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| Top bar shows `m365: (not found)` | Click **Locate m365...**, or install the CLI so `m365` is on the PATH. |
| `Signed in as: (Node.js is not ready - no version chosen in nvm ...)` | nvm (a Node.js version manager) is installed but has no Node.js version chosen, so the CLI cannot start. In a terminal run `nvm install <version>`, then `nvm use <version>` - or install Node.js (**Settings > Set up the CLI**). |
| After updating the CLI to 12.0: `Signed in as: (no answer ...)`, or a Microsoft sign-in page opens in your browser by itself | CLI 12 keeps its sign-in in the computer's own credential store and does not take over the old one, so everyone signs in once more after the update: **Settings > Set up the CLI**, then sign in. |
| CLI 12: a Teams task given a team **name** fails with an access error | CLI 12 looks a team up by name through Microsoft Teams, which needs the Graph permission `Team.ReadBasic.All` on the app the CLI signs in with. Add it and consent, or give the team's id instead of its name. |
| `Signed in as: (the CLI is missing a part it needs to sign in ...)`, or `Cannot find package '@azure/msal-node-extensions'` | CLI 12.1 needs that optional npm package to keep your sign-in, and npm leaves it out without an error when its install step is blocked - for example by AppLocker script rules when npm ran without administrator rights. Open a Command Prompt **as administrator**, run `npm install -g @pnp/cli-microsoft365`, then sign in again. Signing in alone cannot fix it. |
| `Error: [object Object]` | The CLI is hiding a real error. Re-run the command in **Custom command** with `--debug` added to see the actual message (often a missing Graph permission or a premium-license requirement). |
| "Windows protected your PC" on launch | The app isn't code-signed. Click **More info -> Run anyway**. |
| A command says you're not signed in | Run `m365 login` in a terminal, or **Diagnostics -> Login status** to check. |
| Every SharePoint / OneDrive task fails with `{"error":{"error":"invalid_request"}}` while user and group tasks work | The CLI is signed in through the Azure CLI's app, which SharePoint refuses. Run `m365 setup` in a terminal once: let it **create a new app registration** (needs a Global administrator to approve), choose the full permission set and **scripting** use, then `m365 login` again. |
| OneDrive copy: "Could not read who can manage ..." | You need the SharePoint administrator or Global administrator role, and the fix above. |
| App won't start after unzipping | Keep `M365GUI.exe` and its `_internal` folder together in one folder. |
| `Tcl data directory _tcl_data not found` (building yourself) | Run `extract_tcl.py` before PyInstaller, or just use `Build-EXE.bat`. |

---

## Project files

| File | Purpose |
|------|---------|
| `M365GUI.py` | The application window (standard library only) |
| `m365_catalog.py` | The task catalog and command builder, plus search, Pick..., CSV-row and script helpers |
| `m365_workflows.py` | Guided workflows (OneDrive copy, staff hand-off, compromised account, remove all guests, who holds admin roles, files shared by link, Conditional Access review, Team settings review, Power Automate flows and Power Apps review) |
| `m365_web.py` | The browser version |
| `m365_update.py` | macOS / Linux in-app updater and What's new (from GAMGUI) |
| `updatem365gui.ps1` | Windows updater (shipped inside the Windows builds) |
| `installer\` | Inno Setup script (Windows Setup.exe), DMG and deb/rpm build scripts |
| `.github\workflows\build-installers.yml` | Builds all 7 release files on GitHub for a release tag |
| `tests\` | `python tests\test_*.py` - each prints `FAILURES: N` (a fake `m365` - nothing touches your tenant) |
| `extract_tcl.py` | Build helper: bundles Tcl/Tk data for Python 3.14+ |
| `Build-EXE.bat` | One-command build (Windows) |
| `build-app.sh` | One-command build (macOS / Linux) |
| `HOW-TO-GUIDE.txt` | Plain-English guide for non-technical users |
| `README.txt` | Full reference and troubleshooting |
| `CHANGELOG.txt` | Version history |
| `NOTES.md` | Development notes, roadmap, known limitations |

## Contributing

Issues and pull requests are welcome. `M365GUI.py` uses a data-driven task
catalog (the `TASKS` dictionary), so adding a task is a few lines and needs no
new code. Please keep the app dependency-free (standard library only) so it
stays easy to build and audit. Commands were verified against CLI for Microsoft
365 v11; if you add tasks, confirm the syntax with `m365 <command> --help`.

## License and disclaimer

Created by Gabriel Clifton. Licensed under the [Apache License 2.0](LICENSE).

M365GUI runs real administrative commands against a live Microsoft 365 tenant
through the CLI for Microsoft 365. Review the command preview before running,
and test in a non-production tenant first. Provided **as-is, without warranty**.
This is an independent project and is **not affiliated with or endorsed by** the
CLI for Microsoft 365 project, Microsoft, or PnP.
