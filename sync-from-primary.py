#!/usr/bin/python3
"""Pull the AdGuard policy from the miniPC primary (.5) and apply it to this secondary (.3, Docker).

Since 2026-12-06 the miniPC is the primary: edit policy at http://192.168.0.5:3000.
Local addresses (DNS binds, allowed clients, admin UI) are always kept as this host's own.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

import yaml

ROOT = pathlib.Path(__file__).resolve().parent
TARGET = ROOT / 'conf/AdGuardHome.yaml'
CONTAINER = 'eruin-adguardhome'
LOCAL = {'bind_hosts': ['192.168.0.3', '100.64.0.11'], 'allowed_clients': ['192.168.0.0/24', '100.64.0.0/10']}
ADMIN = '192.168.0.3:3000'


def fetch():
    p = subprocess.run(['ssh', '-F', '/dev/null', '-i', str(ROOT / 'secondary-sync-key'), '-o', 'IdentitiesOnly=yes',
                        '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                        '-o', 'UserKnownHostsFile=' + str(ROOT / 'secondary-known-hosts'), '-o', 'ConnectTimeout=10',
                        'eruin@192.168.0.5'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    if p.returncode or len(p.stdout) > 2_000_000:
        raise SystemExit('Could not read the primary configuration (SSH); secondary unchanged')
    config = yaml.safe_load(p.stdout)
    if not isinstance(config, dict) or not isinstance(config.get('dns'), dict) or not config.get('users'):
        raise SystemExit('Invalid primary configuration; secondary unchanged')
    return config


def docker(*args, check=True):
    return subprocess.run(['docker', *args], capture_output=True, text=True, timeout=60, check=check)


def main():
    new = fetch()
    new['dns'].update(LOCAL)
    new.setdefault('http', {})['address'] = ADMIN
    if yaml.safe_load(TARGET.read_text()) == new:
        print('UNCHANGED')
        return
    fd, name = tempfile.mkstemp(prefix='.primary-', suffix='.yaml', dir=TARGET.parent)
    candidate = pathlib.Path(name)
    try:
        with os.fdopen(fd, 'w') as f:
            yaml.safe_dump(new, f, allow_unicode=True, sort_keys=False)
        os.chmod(candidate, 0o600)
        check = docker('exec', CONTAINER, '/opt/adguardhome/AdGuardHome', '--check-config',
                       '--config', '/opt/adguardhome/conf/' + candidate.name,
                       '--work-dir', '/opt/adguardhome/work', check=False)
        if check.returncode:
            raise SystemExit('Primary configuration failed validation; secondary unchanged')
        # Stop first so AdGuard cannot rewrite the file on exit, then swap and start.
        docker('stop', '-t', '8', CONTAINER)
        try:
            os.replace(candidate, TARGET)
        finally:
            docker('start', CONTAINER)
        print('UPDATED: primary policy applied; local addresses preserved')
    finally:
        candidate.unlink(missing_ok=True)


if __name__ == '__main__':
    try:
        main()
    except subprocess.SubprocessError as error:
        sys.exit(f'Secondary sync failed ({type(error).__name__}); check the container')
