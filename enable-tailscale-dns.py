#!/usr/bin/env python3
"""Add the existing server Tailscale address to AdGuard DNS; preserve admin LAN binding."""
import json
import os
from pathlib import Path
import subprocess
from datetime import datetime, timezone
import yaml

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "conf/AdGuardHome.yaml"

def compose(*args):
    subprocess.run(["docker", "compose", *args], cwd=ROOT, check=True)

def replace_file(path, data):
    temporary = path.with_name(path.name + ".tailscale.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)

def main():
    addresses = subprocess.check_output(["tailscale", "ip", "-4"], text=True).splitlines()
    if addresses != ["100.75.87.16"]:
        raise SystemExit("Tailscale address changed; inspect before modifying AdGuard.")
    current = yaml.safe_load(CONFIG.read_text())
    if current["http"]["address"] != "192.168.0.3:3000":
        raise SystemExit("Unexpected admin binding; no changes made.")
    if current["dns"]["bind_hosts"] == ["192.168.0.3", "100.75.87.16"] and set(
            current["dns"]["allowed_clients"]) == {"192.168.0.0/24", "100.64.0.0/10"}:
        print("Tailscale DNS is already configured.")
        return
    if current["dns"]["bind_hosts"] != ["192.168.0.3"]:
        raise SystemExit("Unexpected DNS bindings; no changes made.")
    backup_dir = ROOT / "backups"
    backup_dir.mkdir(mode=0o700, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    backup = backup_dir / f"AdGuardHome.before-tailscale-{stamp}.yaml"
    compose("stop", "adguardhome")
    original = CONFIG.read_bytes()
    try:
        replace_file(backup, original)
        updated = yaml.safe_load(original)
        updated["dns"]["bind_hosts"] = ["192.168.0.3", "100.75.87.16"]
        updated["dns"]["allowed_clients"] = ["192.168.0.0/24", "100.64.0.0/10"]
        replace_file(CONFIG, yaml.safe_dump(updated, sort_keys=False, allow_unicode=True).encode())
        compose("run", "--rm", "--no-deps", "adguardhome", "--check-config",
                "-c", "/opt/adguardhome/conf/AdGuardHome.yaml", "-w", "/opt/adguardhome/work")
        compose("up", "-d", "adguardhome")
    except BaseException:
        replace_file(CONFIG, original)
        compose("up", "-d", "adguardhome")
        raise
    print("Tailscale DNS configured. Original configuration:", backup)

if __name__ == "__main__":
    main()
