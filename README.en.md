<p align="center">
  <img src="assets/banner-en.png" alt="ios-renew — your own iOS app without the App Store or $99 a year" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/license-MIT-101319?style=for-the-badge"></a>
  <img alt="macOS · Xcode 26+" src="https://img.shields.io/badge/macOS-Xcode%2026%2B-2f6fd0?style=for-the-badge&logo=apple&logoColor=white">
  <img alt="Python 3" src="https://img.shields.io/badge/python-3%20%C2%B7%20no%20deps-6b3fd4?style=for-the-badge&logo=python&logoColor=white">
  <a href="https://edemium.ru/vibe/"><img alt="Edemium" src="https://img.shields.io/badge/by-Edemium-b4318f?style=for-the-badge"></a>
</p>

<p align="center">
  <a href="README.md">Русский</a> · <b>English</b>
</p>

---

With a free Apple ID, Xcode signs your app **for 7 days**. Then the icon stays, but the app won't open.

**ios-renew** lives on your Mac and checks the expiry every hour. Three days before it runs out, it rebuilds the app and installs it over the old one — via cable or your home Wi-Fi. App data is kept. It never asks for or stores your Apple ID password.

> We have kept our own calendar app alive this way since November 2026, with no manual renewals.
> Background (in Russian): [edemium.ru article](https://edemium.ru/vibe/prilozhenie-na-iphone-bez-app-store/).

## Quick start

Prepare the Mac and phone once ([what exactly](#-one-time-setup)), then:

```bash
git clone https://github.com/edemium/ios-renew.git && cd ios-renew
python3 setup.py ~/Projects/MyApp
```

The wizard finds your project, scheme, app and widget bundle IDs, Personal Team and iPhone, saves the config, and offers to install right away and enable the hourly check.

## How it works

```mermaid
flowchart TD
    A["⏰ Every hour<br/>LaunchAgent"] --> B{"More than 3 days<br/>left on the profile?"}
    B -- yes --> Z["💤 Do nothing"]
    B -- no --> C{"iPhone reachable?<br/>cable or Wi-Fi"}
    C -- no --> W["⏳ waiting_device<br/>retry in an hour"]
    C -- yes --> D["🔨 xcodebuild<br/>fresh 7-day signing"]
    D --> E{"Did the expiry<br/>move forward?"}
    E -- no --> N["⚠️ not_renewed<br/>+ notification"]
    E -- yes --> F["📲 devicectl<br/>install over"]
    F --> G["✅ installed"]
```

| Step | Why |
|---|---|
| Renew 3 days early | The Mac may be off, the phone away. The margin catches a moment when both are home |
| Move old profiles aside before building | Otherwise Xcode happily re-signs with the same nearly-expired cached profile |
| Success only if the expiry moved | "Build succeeded, nothing renewed" is the sneakiest bug in home-made scripts |
| Check the app and every extension | Each widget has its own profile |
| Install over, never uninstall | Uninstalling wipes the app's data |
| macOS notification on failure | Find out three days early, not when the app won't open |

## 🖐 One-time setup

1. **Xcode → Settings → Accounts** — sign in with your Apple ID.
2. Connect the iPhone by cable and tap **Trust This Computer**.
3. In the project: **Signing & Capabilities → Team** — your Personal Team, **Automatically manage signing** on. Press **Run**.
4. Enable **Developer Mode** on the iPhone (Settings → Privacy & Security).
5. For Wi-Fi renewals: select the iPhone in **Finder** and enable **Show this iPhone when on Wi-Fi**.

## Commands

```bash
python3 setup.py [project folder]   # setup wizard
python3 renew.py --force            # build and install now
python3 renew.py --status           # current expiry and last attempt
python3 enable.py                   # enable the hourly check (after one successful install)
touch "$RENEW_HOME/force-next-renewal"   # install at the next check when the phone is reachable
```

`RENEW_HOME` is the folder with config and logs for one app on one phone (default `~/Library/Application Support/ios-renew/<name>`); the wizard prints ready-to-run commands.

## Statuses

| | Status | Meaning | What to do |
|---|---|---|---|
| ✅ | `installed` | renewed and installed | nothing |
| ⏳ | `waiting_device` | phone not reachable | wait for the next hourly check |
| ⚠️ | `not_renewed` | Xcode reused the old profile | `renew.py --force`; if it repeats, build once from Xcode |
| ❌ | `failed` | build or install failed | `last-build.log`, `last-command-error.log` in `RENEW_HOME` |

## Free Apple ID limits

From [Apple's comparison page](https://developer.apple.com/support/compare-memberships/): 7-day profiles, up to 3 apps per device, 10 App IDs per 7 days, 3 devices; no server push and no iCloud. Widgets, local notifications and Live Activities started on the device work.

> [!IMPORTANT]
> For **your own apps on your own devices**. Shipping to customers or staff needs the paid program and TestFlight or the App Store.

## FAQ

<details>
<summary><b>"No Accounts" — renewal stopped</b></summary>

Xcode sometimes signs out of the Apple ID after command-line builds. You'll get a notification. Fix by hand: Signing & Capabilities → Team → **Add an Account…**, then `renew.py --force`.
</details>

<details>
<summary><b>The phone is nearby but the status is waiting_device</b></summary>

Usually another network or a long sleep. Plug in the cable or wait. Check with `xcrun devicectl list devices`.
</details>

<details>
<summary><b>Several apps or a second phone?</b></summary>

One `RENEW_HOME` = one app on one phone. Run `setup.py` again for each. Mind the limits: 3 devices, 3 apps per device.
</details>

<details>
<summary><b>Is my password sent anywhere?</b></summary>

No. Signing is done by Xcode with the account it already has. Three small Python files, no dependencies — readable in ten minutes.
</details>

## Don't publish

`config.json`, `status.json`, `ProfileBackups`, `.mobileprovision` files and build logs (team ID, device ID, paths with your username). Already in `.gitignore`.

## Project status

Early version. The logic comes from the working script we use for our own app; this generic version is being verified on a real iPhone. No Mac Catalyst yet. Found a bug? [Open an issue](https://github.com/edemium/ios-renew/issues).

---

<p align="center">
  Made by <a href="https://edemium.ru/vibe/">Edemium</a> — we take vibe-coded projects to production.<br>
  <sub>MIT</sub>
</p>
