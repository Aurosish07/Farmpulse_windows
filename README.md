# FarmPulses for Windows 10 and 11

This project builds a single-PC, offline edition for a fresh Windows 10 or 11 x64 installation. It is a development build. One x64 installer targets both versions. The desktop app bundles Electron, Node.js and Python. The packaging hook copies the build machine’s x64 Node executable and license alongside the staged services. Windows 10 32-bit and native ARM64 builds are outside this target.

[Electron 45.8.2](https://github.com/electron/electron/tree/v45.8.2#platform-support) lists Windows 10 and newer. [Python 3.12](https://docs.python.org/3.12/using/windows.html) supports Windows 8.1 and newer. The installer checks for Windows 10 or later. Use a Windows edition still receiving security updates.

## What runs locally

Electron starts a production Next.js server and a packaged Django/Waitress process on randomly assigned loopback ports. A local gateway checks a new private session value on each launch. The desktop window blocks external network requests and uses an in-memory browser profile. Live weather and remote geocoding are disabled. The first launch creates a local administrator and the first farm together. Subsequent launches start at sign-in.

SQLite, uploads, a per-installation signing secret and backups live under `%LOCALAPPDATA%\FarmPulses\Data`. Keep the same Windows account when upgrading. No client-side Docker, Node, Python, database service or cloud account is intended.

## Developer build

Use a private Windows 10 or 11 x64 build machine with Git, Python 3.12 and the Python launcher, Node 24 with npm, PowerShell and Microsoft Edge. The build computer needs network access for package downloads. Use a short local path to limit Windows path length issues.

1. Clone this project. From the project root, clone the two authorized source repositories into `.private/backend` and `.private/frontend`. Use complete Git checkouts containing the exact commits pinned in `scripts/stage.py`.
2. Run the following in PowerShell from the project root.

```powershell
.\scripts\build.ps1
```

The script exports tracked files from the pinned revisions into disposable staging folders. It applies desktop settings, replaces cloud upload operations, disables online dashboard calls, installs build dependencies, runs the API tests, freezes the Python service, builds the production site and exercises it in Edge. It then builds a per-user NSIS installer and tests the unpacked Electron app with a temporary profile.

Only consider `dist/FarmPulses-Setup-0.1.0.exe` a candidate if the entire script succeeds. No release is published. Signing is not configured. Keep private checkouts, staged files, binaries and build logs out of public repositories. Never commit a client profile or production secrets.

### Retry packaging

If the browser test passed and the unpacked app failed, close any FarmPulses windows. With the same staged frontend and backend, run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build.ps1 -ResumePackaging
```

This repeats the browser checks, rebuilds the installer and retests the packaged app. If startup fails, look for `FarmPulses startup failed` above the Playwright exception. Keep the resulting installer out of distribution until the relaunch test passes. Use the full build after changing the backend or frontend.

## Tests

- `npm test` exercises local routing, launch credentials, origin checks and upload forwarding.
- `python tests/smoke.py` runs against the staged service. Pass the frozen executable path to repeat the checks against the packaged service. These tests use a temporary database and synthetic records.
- `node tests/browser.cjs` runs setup, sign-in, farm selection and dashboard checks with external browser requests blocked. Set `CHROMIUM_PATH` to a local Chromium-compatible executable. Supply the unpacked desktop executable as an argument to run the Electron check instead.

## Data and pilot release

The first startup of a day with an existing database takes a verified ZIP snapshot of SQLite and media before migrations. The seven most recent daily archives stay in the local backups directory. These archives are unencrypted and share the same disk. Keep protected copies on separate storage. There is no automatic cross-PC synchronization or built-in restore screen.

Test the same installer on two clean, disconnected x64 PCs or VMs before client use. Record the OS build and installer hash for each run.

| Test system | Install and first farm | Restart and sign in | Upgrade, restore and uninstall |
| --- | --- | --- | --- |
| Windows 10 22H2 x64 (19045) | Pending | Pending | Pending |
| Windows 11 x64 | Pending | Pending | Pending |

The packaged Electron test signs in again after relaunch and opens the farm created on first use. Run it on either developer test host with `node tests/browser.cjs dist/win-unpacked/FarmPulses.exe` after the build.

Check first launch, file uploads, Excel save dialogs, an application restart, shutdown without leftover processes and upgrade with existing data. Rehearse recovery with a separate test profile and compare restored records and files. Confirm the local data directory survives uninstall. Review dependency and signing requirements before distribution.

When changing either source revision, review the staging transformations before changing the pins. In particular, verify dynamic routes, local media handling, new external calls and database migrations.
