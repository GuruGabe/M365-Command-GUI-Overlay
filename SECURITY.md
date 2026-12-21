# Security Policy

## Supported versions

Only the newest version of M365GUI gets security fixes.

| Version | Supported |
| ------- | --------- |
| [Newest release](https://github.com/GuruGabe/M365-Command-GUI-Overlay/releases/latest) | Yes |
| Any older version | No - please update |

How to update: see
[Updating M365GUI and the CLI](https://github.com/GuruGabe/M365-Command-GUI-Overlay/wiki/Update-M365GUI-and-the-CLI)
in the manual.

## Reporting a security problem

**Please do not report security problems in a public issue or discussion.**

Report them privately on GitHub:

1. Open [Report a vulnerability](https://github.com/GuruGabe/M365-Command-GUI-Overlay/security/advisories/new)
   (you need a GitHub account), or go to this page's **Security** tab and click
   **Report a vulnerability**.
2. Describe the problem. These help the most:
   - the M365GUI version, and whether it is the desktop or the browser version
   - your operating system and the version of the CLI for Microsoft 365
   - the steps that show the problem, and what someone could do with it
3. **Leave out anything private:** passwords, tokens, client secrets, certificates, the
   CLI's sign-in files (`.cli-m365-...` in your user folder), and the names or addresses
   of real users. Use made-up ones such as `pat@contoso.com`.

Only you and the maintainer of M365GUI can see the report. Answers come in the same
place. When a problem is confirmed, the fix goes into a new release and its release
notes.

## What belongs here

- **M365GUI itself:** the desktop version, the browser version, the installers and the
  updater.
- **Not the CLI for Microsoft 365.** M365GUI runs the
  [CLI for Microsoft 365](https://github.com/pnp/cli-microsoft365), which is a separate
  project. Please report security problems in the CLI to that project.

Other problems and ideas are welcome as normal
[issues](https://github.com/GuruGabe/M365-Command-GUI-Overlay/issues).

More about using M365GUI safely:
[Safety and security](https://github.com/GuruGabe/M365-Command-GUI-Overlay/wiki/Safety-and-Security)
in the manual.
