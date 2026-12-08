#!/usr/bin/env python3
"""Register the hourly launchd check, but only after one renew.py --force has really installed
the app (status.json says installed). Copies renew.py next to the data so the agent does not
depend on the repo folder. Usage: RENEW_HOME=<data folder> python3 enable.py"""
import json, os, plistlib, shutil, subprocess
from pathlib import Path

home = Path(os.environ.get('RENEW_HOME') or Path.home() / 'Library/Application Support/ios-renew/default')
c = json.loads((home / 'config.json').read_text()); s = json.loads((home / 'status.json').read_text())
if s.get('status') != 'installed': raise SystemExit('Run renew.py --force successfully first; agent not enabled')
label = 'local.ios-renew.' + c.get('name', 'app').lower()
plist = Path.home() / 'Library/LaunchAgents' / (label + '.plist'); domain = 'gui/' + str(os.getuid())
runner = home / 'renew.py'; shutil.copy2(Path(__file__).with_name('renew.py'), runner); runner.chmod(0o600)
job = {'Label': label, 'ProgramArguments': ['/usr/bin/python3', str(runner)], 'StartInterval': 3600, 'RunAtLoad': True,
       'ProcessType': 'Interactive', 'WorkingDirectory': str(home), 'EnvironmentVariables': {'RENEW_HOME': str(home)},
       'StandardOutPath': str(home / 'agent.log'), 'StandardErrorPath': str(home / 'agent-error.log')}
if plist.exists() and plistlib.loads(plist.read_bytes()).get('Label') != label: raise SystemExit('Different LaunchAgent exists; not overwriting')
plist.parent.mkdir(exist_ok=True); plist.write_bytes(plistlib.dumps(job)); plist.chmod(0o600)
subprocess.run(['launchctl', 'bootout', domain + '/' + label], capture_output=True)
subprocess.run(['launchctl', 'bootstrap', domain, str(plist)], check=True)
print('Hourly check registered: ' + label)
