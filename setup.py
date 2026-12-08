#!/usr/bin/env python3
"""Interactive setup: finds your Xcode project, scheme, bundle IDs, Personal Team and paired
iPhone, then writes config.json for renew.py. Read-only towards Xcode and the phone.

Usage:  python3 setup.py [path/to/project-folder-or-.xcodeproj] [--dry-run]
"""
import json, os, subprocess, sys, tempfile
from pathlib import Path

B, D, G, Y, R, X = '\033[1m', '\033[2m', '\033[32m', '\033[33m', '\033[31m', '\033[0m'
if not sys.stdout.isatty():
    B = D = G = Y = R = X = ''


def ok(t): print(f'  {G}✓{X} {t}')
def warn(t): print(f'  {Y}!{X} {t}')
def die(t): print(f'\n  {R}✗ {t}{X}\n'); sys.exit(1)
def step(n, t): print(f'\n{B}{n}. {t}{X}')


def sh(args, timeout=120):
    r = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        die(f'{args[0]} {args[1] if len(args) > 1 else ""} failed:\n{(r.stderr or r.stdout).strip()[-600:]}')
    return r.stdout


def choose(title, items, label):
    """items: list of (value, text). One item -> taken automatically."""
    if len(items) == 1:
        ok(f'{title}: {B}{items[0][1]}{X}')
        return items[0][0]
    print(f'  {title}:')
    for i, (_, t) in enumerate(items, 1):
        print(f'    {B}{i}{X}) {t}')
    while True:
        a = inp(f'  {label} {D}[1-{len(items)}, Enter = 1]{X}: ') or '1'
        if a.isdigit() and 1 <= int(a) <= len(items):
            return items[int(a) - 1][0]


def inp(prompt):
    try:
        return input(prompt).strip()
    except EOFError:
        print(); return ''


def ask(q, default):
    a = inp(f'  {q} {D}[{default}]{X}: ')
    return a or default


def find_project(arg):
    p = Path(arg).expanduser().resolve() if arg else Path.cwd()
    if p.suffix in ('.xcodeproj', '.xcworkspace'):
        return p
    ws = [x for x in p.glob('*.xcworkspace')]
    pr = [x for x in p.glob('*.xcodeproj')]
    found = ws or pr or [x for x in p.glob('*/*.xcworkspace')] or [x for x in p.glob('*/*.xcodeproj')]
    if not found:
        die(f'No .xcodeproj or .xcworkspace in {p}. Run: python3 setup.py /path/to/your/project')
    return choose('Project', [(x, str(x.relative_to(p)) if x.is_relative_to(p) else str(x)) for x in found], 'Which one')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry-run' in sys.argv
    print(f'\n{B}ios-renew setup{X} {D}— keep your own iOS app alive with a free Apple ID{X}')

    step(1, 'Xcode project')
    proj = find_project(args[0] if args else None)
    kind = '-workspace' if proj.suffix == '.xcworkspace' else '-project'
    ok(f'{proj.name}')
    info = json.loads(sh(['xcodebuild', '-list', '-json', kind, str(proj)]))
    schemes = (info.get('workspace') or info.get('project') or {}).get('schemes') or []
    if not schemes:
        die('No shared schemes found. In Xcode: Product → Scheme → Manage Schemes → tick "Shared".')
    side = ('widget', 'extension', 'test', 'intent', 'watch', 'clip')
    schemes.sort(key=lambda s: any(w in s.lower() for w in side))
    scheme = choose('Scheme', [(s, s) for s in schemes], 'Scheme')

    step(2, 'Bundle IDs and Personal Team')
    settings = json.loads(sh(['xcodebuild', '-showBuildSettings', '-json', kind, str(proj), '-scheme', scheme,
                              '-configuration', 'Release', '-destination', 'generic/platform=iOS'], timeout=300))
    apps = [s['buildSettings'] for s in settings if s['buildSettings'].get('WRAPPER_EXTENSION') == 'app']
    exts = [s['buildSettings'] for s in settings if s['buildSettings'].get('WRAPPER_EXTENSION') == 'appex']
    if not apps:
        die('This scheme does not build an iOS app.')
    app = apps[0]
    bundle = app.get('PRODUCT_BUNDLE_IDENTIFIER')
    ok(f'App: {B}{bundle}{X}')
    # extensions embedded by the app may not show up in the scheme's settings: look through all targets
    if kind == '-project':
        allt = json.loads(sh(['xcodebuild', '-showBuildSettings', '-json', kind, str(proj), '-alltargets',
                              '-configuration', 'Release'], timeout=300))
        exts += [s['buildSettings'] for s in allt if s['buildSettings'].get('WRAPPER_EXTENSION') == 'appex']
    ext_ids = sorted({e['PRODUCT_BUNDLE_IDENTIFIER'] for e in exts
                      if (e.get('PRODUCT_BUNDLE_IDENTIFIER') or '').startswith(bundle + '.')})
    if kind == '-workspace' and not ext_ids:
        warn('Workspace: if the app embeds widgets/extensions, add their bundle IDs to "extensions" in config.json.')
    for e in ext_ids:
        ok(f'Extension: {e}')
    team = app.get('DEVELOPMENT_TEAM') or ''
    if team:
        ok(f'Team: {team}')
    else:
        warn('No team set. Open the project in Xcode → Signing & Capabilities → Team → your Apple ID (Personal Team).')
        team = ask('Team ID (10 characters)', 'ABCDE12345')

    step(3, 'iPhone')
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / 'devices.json'
        sh(['xcrun', 'devicectl', 'list', 'devices', '--json-output', str(out)])
        devs = json.loads(out.read_text())['result']['devices']
    phones = []
    for d in devs:
        p = d.get('properties') or {}
        hw, st, cn = p.get('hardware') or d.get('hardwareProperties') or {}, p.get('state') or d.get('deviceProperties') or {}, \
            p.get('connection') or d.get('connectionProperties') or {}
        if hw.get('reality') == 'simulated' or hw.get('platform') not in ('iOS', 'iPadOS') or not hw.get('udid'):
            continue
        if cn.get('pairingState') != 'paired':
            continue
        how = {'wired': 'cable', 'localNetwork': 'Wi-Fi'}.get(cn.get('transportType'), cn.get('transportType') or '?')
        phones.append((hw['udid'], f"{st.get('name', 'iPhone')} · {hw.get('marketingName', '')} · {how}"))
    if not phones:
        die('No paired iPhone. Connect it by cable, tap "Trust", run the app once from Xcode, then try again.')
    device = choose('Device', phones, 'Device')

    step(4, 'Config')
    name = ask('Short name', scheme)
    home = Path(os.environ.get('RENEW_HOME') or Path.home() / 'Library/Application Support/ios-renew' / name.lower())
    cfg = {'name': name, ('workspace' if kind == '-workspace' else 'project'): str(proj), 'scheme': scheme,
           'configuration': 'Release', 'bundle': bundle, 'extensions': ext_ids, 'team': team, 'device': device,
           'renewDaysBefore': 3, 'retryHours': 6}
    if dry:
        shown = {**cfg, 'team': cfg['team'][:2] + '…', 'device': cfg['device'][:4] + '…'}
        print(json.dumps(shown, indent=2, ensure_ascii=False))
        ok('Dry run: nothing written.')
        return
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = home / 'config.json'
    if path.exists() and inp(f'  {path} exists. Overwrite? [y/N]: ').lower() != 'y':
        die('Kept the existing config.')
    path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False)); path.chmod(0o600)
    ok(f'Saved {path}')

    here = Path(__file__).resolve().parent
    q = lambda s: "'" + str(s).replace("'", "'\\''") + "'"
    env = f'RENEW_HOME={q(home)}'
    print(f'\n{B}Next{X}')
    print(f'  1. First install, phone on cable:  {G}{env} python3 {q(here / "renew.py")} --force{X}')
    print(f'  2. Then enable the hourly check:    {G}{env} python3 {q(here / "enable.py")}{X}')
    if inp('\n  Run step 1 now? [y/N]: ').lower() == 'y':
        r = subprocess.run([sys.executable, str(here / 'renew.py'), '--force'], env={**os.environ, 'RENEW_HOME': str(home)})
        if r.returncode == 0 and inp('  Enable the hourly check now? [y/N]: ').lower() == 'y':
            subprocess.run([sys.executable, str(here / 'enable.py')], env={**os.environ, 'RENEW_HOME': str(home)})


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print()
