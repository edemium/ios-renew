# ios-renew

**Keep your own iOS app on your own iPhone — no App Store, no $99/year Apple Developer Program.**

[Русская версия](README.md)

With a free Apple ID, Xcode signs your app for only 7 days. After that the icon stays, but the app won't open. `ios-renew` fixes this on your Mac: every hour it checks the signing expiry and, a few days before it runs out, rebuilds the app and installs it over the old one — via cable or your home Wi-Fi. App data is kept.

We have kept our own calendar app alive this way since November 2026 with no manual renewals. Background (in Russian): [article on edemium.ru](https://edemium.ru/vibe/prilozhenie-na-iphone-bez-app-store/).

## Features

- Renews N days before expiry (default: 3 of 7), not at the last minute.
- Never reads or stores your Apple ID password: it uses the account already signed in to Xcode.
- Installs over the existing app with `xcrun devicectl`, so app data survives.
- Counts a renewal as successful **only** if the profile expiry actually moved forward. If Xcode reuses an old cached profile, nothing is installed and the status is `not_renewed`.
- Moves this app's previous profiles aside before building so Xcode fetches fresh ones; restores them if the build fails.
- Verifies the app and every embedded extension (widgets), runs `codesign --verify`, and confirms the new build is really on the phone.
- Shows a macOS notification on failure.

## Free Apple ID limits

From [Apple's membership comparison](https://developer.apple.com/support/compare-memberships/):

- provisioning profiles expire after **7 days**;
- up to **3 apps** per device;
- up to **10 App IDs** per 7 days and **3 devices**;
- no server push notifications and no iCloud. Local notifications, widgets and Live Activities started on the device work.

This is for **your own apps on your own devices**. To ship to customers or staff you need the paid program and TestFlight or the App Store.

## One-time setup

1. A Mac with Xcode and Python 3 (the system `/usr/bin/python3` is fine).
2. Sign in to Xcode with your Apple ID: **Xcode → Settings → Accounts**.
3. Connect the iPhone by cable and tap "Trust This Computer".
4. Run the app once from Xcode (Signing & Capabilities → Team: your Personal Team, Automatic signing → Run). The iPhone will ask you to enable **Developer Mode** (Settings → Privacy & Security).
5. For Wi-Fi renewals: select the iPhone in Finder and enable **"Show this iPhone when on Wi-Fi"**.

## Install

```bash
git clone https://github.com/edemium/ios-renew.git
cd ios-renew

# one data folder = one app on one phone
export RENEW_HOME="$HOME/Library/Application Support/ios-renew/myapp"
mkdir -p "$RENEW_HOME"
cp config.example.json "$RENEW_HOME/config.json"
```

Fill in `config.json`:

| Key | Meaning | Where to find it |
|---|---|---|
| `name` | short app name (used in the agent label) | anything |
| `project` or `workspace` | path to `.xcodeproj` or `.xcworkspace` | your project |
| `scheme` | build scheme | Xcode → Product → Scheme |
| `bundle` | app bundle identifier | Signing & Capabilities |
| `extensions` | bundle IDs of all embedded extensions (widgets etc.) | each extension target; `[]` if none |
| `team` | your Personal Team ID (10 characters) | Build Settings → Development Team |
| `device` | iPhone identifier | `xcrun devicectl list devices` |
| `renewDaysBefore` | days before expiry to renew | default 3 |
| `retryHours` | retry interval after a failure | default 6 |

First run by hand, phone on cable:

```bash
python3 renew.py --force
python3 renew.py --status
```

If the status is `installed`, enable the hourly check:

```bash
python3 enable.py
```

`enable.py` copies `renew.py` into the data folder and registers a LaunchAgent (hourly and at login). It refuses to run before one successful install — by design.

## Commands

```bash
python3 renew.py             # normal check (the agent runs it hourly)
python3 renew.py --force     # build and install now
python3 renew.py --status    # print status
touch "$RENEW_HOME/force-next-renewal"   # install at the next check when the phone is reachable
```

## Statuses

| Status | Meaning | What to do |
|---|---|---|
| `installed` | renewed and installed | nothing |
| `waiting_device` | phone not reachable | wait for the next hourly check; usually the phone is on another network |
| `not_renewed` | Xcode reused the old profile | `renew.py --force`; if it repeats, build to the phone from Xcode once |
| `failed` | build or install failed | see `last-build.log` and `last-command-error.log` |

## Known issues

- **Xcode signs out of the Apple ID** after command-line builds. The build fails with "No Accounts" and you get a notification. Fix by hand: Signing & Capabilities → Team → Add an Account…
- **Phone "not found" while it's nearby** — usually another network or a long sleep. Plug in the cable or wait.
- **No free slot** — the device already has 3 free-signed apps.
- **Mac off longer than the margin** — the app won't open until the next successful signing. Data is kept.
- **Never delete the app** from the phone: its local data goes with it. Renewals always install over it.

## Security

- No passwords are requested or stored.
- Don't publish your `config.json`, `status.json`, `ProfileBackups`, `.mobileprovision` files or build logs: they contain your team ID, device ID and paths with your username. They're in `.gitignore`.

## Status

Early version. The logic comes from the working script we use for our own app; this generic version is being verified on a real iPhone. Mac Catalyst is not included. Found a bug? Open an issue.

License: MIT.
