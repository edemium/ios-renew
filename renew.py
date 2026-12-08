#!/usr/bin/env python3
"""Keep a free-account (Personal Team) iOS app alive: re-sign and reinstall it before the
7-day provisioning profile expires, using the Apple ID already signed in to Xcode.

No passwords are read, accepted or stored. Settings live in config.json next to this
script's data folder (RENEW_HOME, default ~/Library/Application Support/ios-renew/<name>).

config.json example (see config.example.json; nothing here is secret but keep it private):
{
  "name": "MyApp",
  "project": "/path/to/MyApp.xcodeproj",      # or "workspace": "/path/to/MyApp.xcworkspace"
  "scheme": "MyApp",
  "configuration": "Release",
  "bundle": "com.example.myapp",
  "extensions": ["com.example.myapp.widgets"], # optional: every embedded .appex bundle id
  "team": "ABCDE12345",                         # Personal Team id from Xcode
  "device": "<iPhone identifier from `xcrun devicectl list devices`>",
  "renewDaysBefore": 3,
  "retryHours": 6
}
Usage: renew.py            # hourly from launchd; does nothing until renewDaysBefore
       renew.py --force    # build and install now
       renew.py --status   # print status.json
       touch $RENEW_HOME/force-next-renewal  # install at the next check when the phone is reachable
"""
import argparse, datetime as dt, fcntl, json, os, plistlib, shutil, subprocess, sys, tempfile, uuid
from pathlib import Path

UTC = dt.timezone.utc
HOME = Path(os.environ.get('RENEW_HOME') or Path.home() / 'Library/Application Support/ios-renew/default')
PROFILE_DIRS = [Path.home() / 'Library/Developer/Xcode/UserData/Provisioning Profiles',
                Path.home() / 'Library/MobileDevice/Provisioning Profiles']


def run(args, timeout=60):
    r = subprocess.run([str(x) for x in args], capture_output=True, timeout=timeout)
    if r.returncode:
        log = HOME / 'last-command-error.log'; log.write_bytes(r.stdout + b'\n' + r.stderr); log.chmod(0o600)
        raise RuntimeError('Command failed: ' + str(args[0]) + ' (see last-command-error.log)')
    return r.stdout


def notify(text):
    """macOS notification so a broken renewal is noticed days before the app stops opening."""
    try:
        msg = text.replace('\\', ' ').replace('"', "'")[:200]
        subprocess.run(['osascript', '-e', f'display notification "{msg}" with title "ios-renew" sound name "Basso"'],
                       capture_output=True, timeout=10)
    except Exception:
        pass


def save(path, value):
    tmp = path.with_suffix('.tmp'); tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2)); tmp.chmod(0o600); tmp.replace(path)


def read_profile(path):
    """embedded.mobileprovision is a signed CMS blob; `security cms -D` returns the plist inside."""
    return plistlib.loads(run(['security', 'cms', '-D', '-i', path]))


def validate(p, c, bundle, allow_expired=False):
    if p.get('Entitlements', {}).get('application-identifier') != c['team'] + '.' + bundle: raise RuntimeError('Signing identity mismatch for ' + bundle)
    if p.get('TeamIdentifier') is not None and c['team'] not in p['TeamIdentifier']: raise RuntimeError('Provisioning team mismatch')
    if c['device'] not in p.get('ProvisionedDevices', []): raise RuntimeError('iPhone is not in the provisioning profile')
    expiry = p['ExpirationDate'].replace(tzinfo=UTC)
    if not allow_expired and expiry <= dt.datetime.now(UTC): raise RuntimeError('Provisioning profile is expired')
    return expiry


def bundle_profiles(app, c):
    """Check the app and every embedded extension; each has its own profile."""
    expected = set(c.get('extensions') or [])
    paths = {c['bundle']: app}
    for ext in (app / 'PlugIns').glob('*.appex') if (app / 'PlugIns').exists() else []:
        bid = plistlib.loads((ext / 'Info.plist').read_bytes()).get('CFBundleIdentifier')
        if bid not in expected: raise RuntimeError('Unexpected embedded extension ' + str(bid))
        paths[bid] = ext
    missing = expected - set(paths)
    if missing: raise RuntimeError('Expected extension missing: ' + ', '.join(sorted(missing)))
    records = {}
    for bid, path in paths.items():
        if plistlib.loads((path / 'Info.plist').read_bytes()).get('CFBundleIdentifier') != bid: raise RuntimeError('Bundle id mismatch')
        p = read_profile(path / 'embedded.mobileprovision'); expiry = validate(p, c, bid); uuid.UUID(p['UUID'])
        records[bid] = {'profileUUID': p['UUID'], 'expires': expiry.isoformat()}
    return records, min(dt.datetime.fromisoformat(x['expires']) for x in records.values())


def recorded_expiry(old):
    values = [x['expires'] for x in (old.get('profiles') or {}).values() if x.get('expires')]
    return min(dt.datetime.fromisoformat(x) for x in values) if values else None


def move_cached_profiles(old, c, now):
    """Xcode happily re-signs with a cached, nearly expired profile. Move aside only the exact
    profiles this app used last time (verified by UUID, team and bundle), so Xcode must fetch
    fresh ones. Everything is restored if the build fails."""
    backups = HOME / 'ProfileBackups'; moved = []
    try:
        for bid, rec in (old.get('profiles') or {}).items():
            pid = str(uuid.UUID(rec['profileUUID']))
            for i, folder in enumerate(PROFILE_DIRS):
                cached = folder / (pid + '.mobileprovision')
                if not cached.exists(): continue
                check = read_profile(cached); validate(check, c, bid, allow_expired=True)
                if check.get('UUID') != pid: raise RuntimeError('Cached profile UUID mismatch')
                backups.mkdir(exist_ok=True, mode=0o700)
                backup = backups / f"{pid}-{now:%Y%m%d%H%M%S}-{i}.mobileprovision"
                shutil.move(cached, backup); backup.chmod(0o600); moved.append((cached, backup))
    except Exception:
        restore(moved); raise
    return moved


def restore(moved):
    for cached, backup in moved:
        if not cached.exists(): shutil.copy2(backup, cached)


def device_ready(c):
    """CoreDevice finds the phone over USB or, once paired, over the same local network.
    Phone away / asleep / other Wi-Fi -> not ready; try again next hour."""
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / 'device.json'
        try:
            r = subprocess.run(['xcrun', 'devicectl', 'device', 'info', 'details', '--device', c['device'],
                                '--json-output', out, '--timeout', '15'], capture_output=True, timeout=25)
        except subprocess.TimeoutExpired:
            return False
        if r.returncode: return False
        res = json.loads(out.read_text()).get('result', {})
        # Xcode 27 moved this to properties.connection (state); older Xcode: connectionProperties (tunnelState)
        new = (res.get('properties') or {}).get('connection') or {}
        old = res.get('connectionProperties') or {}
        paired = (new.get('pairingState') or old.get('pairingState')) == 'paired'
        state = new.get('state') or old.get('tunnelState')
        return paired and state not in ('unavailable', 'disconnected')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--force', action='store_true'); ap.add_argument('--status', action='store_true'); a = ap.parse_args()
    HOME.mkdir(parents=True, exist_ok=True, mode=0o700)
    state_path = HOME / 'status.json'
    if a.status:
        print(state_path.read_text() if state_path.exists() else 'Not installed yet'); return
    with (HOME / 'renew.lock').open('w') as lock:
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: return
        force_once = HOME / 'force-next-renewal'
        if force_once.exists(): a.force = True
        c = json.loads((HOME / 'config.json').read_text()); now = dt.datetime.now(UTC)
        old = json.loads(state_path.read_text()) if state_path.exists() else {}
        old_expiry = recorded_expiry(old)
        if not a.force and old_expiry and old_expiry - now > dt.timedelta(days=c.get('renewDaysBefore', 3)): return
        if not a.force and old.get('attempted') and now - dt.datetime.fromisoformat(old['attempted']) < dt.timedelta(hours=c.get('retryHours', 6)): return
        if not device_ready(c):
            save(state_path, {**old, 'status': 'waiting_device', 'message': 'Waiting for the paired iPhone (cable or same Wi-Fi).'}); return
        state = {**old, 'attempted': now.isoformat(), 'status': 'building'}; save(state_path, state)
        derived = HOME / 'Build'
        target = ['-workspace', c['workspace']] if c.get('workspace') else ['-project', c['project']]
        cmd = ['xcodebuild', *target, '-scheme', c['scheme'], '-configuration', c.get('configuration', 'Release'),
               '-destination', 'id=' + c['device'], '-derivedDataPath', derived,
               '-allowProvisioningUpdates', '-allowProvisioningDeviceRegistration',
               'DEVELOPMENT_TEAM=' + c['team'], 'CODE_SIGN_STYLE=Automatic', 'build']
        moved = move_cached_profiles(old, c, now); ok = False
        try:
            with (HOME / 'last-build.log').open('wb') as out:
                if subprocess.run([str(x) for x in cmd], stdout=out, stderr=subprocess.STDOUT, timeout=900).returncode:
                    raise RuntimeError('Build/signing failed (often "No Accounts": sign in again in Xcode). See last-build.log')
            apps = list((derived / 'Build/Products').glob(c.get('configuration', 'Release') + '-iphoneos/*.app'))
            if len(apps) != 1: raise RuntimeError('Expected exactly one built .app')
            app = apps[0]
            profiles, expiry = bundle_profiles(app, c)
            run(['codesign', '--verify', '--deep', '--strict', app]); ok = True
        finally:
            if not ok: restore(moved)
        if old_expiry and expiry <= old_expiry:
            save(state_path, {**state, 'status': 'not_renewed', 'message': 'Xcode reused the old profile; expiry did not move. Not installed.'})
            notify('Not renewed: Xcode reused the old profile. Run renew.py --force or check Xcode.'); return
        # Never uninstall: installing over the same bundle id keeps the app's data.
        run(['xcrun', 'devicectl', 'device', 'install', 'app', '--device', c['device'], app, '--timeout', '120'], timeout=140)
        info = plistlib.loads((app / 'Info.plist').read_bytes())
        with tempfile.TemporaryDirectory() as td:
            listing = Path(td) / 'apps.json'
            run(['xcrun', 'devicectl', 'device', 'info', 'apps', '--device', c['device'], '--bundle-id', c['bundle'], '--json-output', listing, '--timeout', '30'], timeout=40)
            got = next((x for x in json.loads(listing.read_text()).get('result', {}).get('apps', []) if x.get('bundleIdentifier') == c['bundle']), None)
            if not got or str(got.get('bundleVersion')) != str(info['CFBundleVersion']): raise RuntimeError('Install not confirmed on the iPhone')
        if force_once.exists(): force_once.unlink()
        save(state_path, {'status': 'installed', 'installed': dt.datetime.now(UTC).isoformat(), 'attempted': now.isoformat(),
                          'expires': expiry.isoformat(), 'profiles': profiles, 'version': info.get('CFBundleShortVersionString'), 'build': info['CFBundleVersion']})
        print('Installed; profile expires ' + expiry.isoformat())


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        HOME.mkdir(parents=True, exist_ok=True, mode=0o700)
        p = HOME / 'status.json'; old = json.loads(p.read_text()) if p.exists() else {}
        save(p, {**old, 'status': 'failed', 'attempted': dt.datetime.now(UTC).isoformat(), 'message': str(e)})
        notify('Renewal failed: ' + str(e))
        print(str(e), file=sys.stderr); sys.exit(1)
