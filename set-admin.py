#!/usr/bin/env python3
"""Set owner-chosen AdGuard credentials locally without putting secrets in argv."""
import argparse
import getpass
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

import bcrypt
import yaml

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "conf" / "AdGuardHome.yaml"

def compose(*args, **kwargs):
    return subprocess.run(["docker", "compose", *args], cwd=ROOT, check=True, **kwargs)

def atomic_write(path, content):
    temporary = path.with_name(path.name + ".owner-setup.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check prerequisites without changing credentials")
    args = parser.parse_args()
    config = yaml.safe_load(CONFIG.read_text())
    hosts = set(config["dns"]["bind_hosts"])
    if config["http"]["address"] != "192.168.0.3:3000" or not (
            "192.168.0.3" in hosts and hosts <= {"192.168.0.3", "100.75.87.16"}):
        raise SystemExit("Private address bindings differ from this installation. Inspect the configuration before proceeding.")
    if args.check:
        print("PyYAML/bcrypt available; configuration writable:", os.access(CONFIG, os.W_OK))
        locked = config.get("users") == [{"name": "setup-required", "password": "!"}]
        print("Admin state:", "locked pending owner setup" if locked else "owner credentials already configured")
        return
    if not sys.stdin.isatty():
        raise SystemExit("Run this script directly in the server terminal. Do not send passwords through chat or arguments.")
    username = input("관리자 아이디: ").strip()
    if not username or username == "setup-required" or any(char in username for char in "\r\n:"):
        raise SystemExit("다른 유효한 관리자 아이디를 입력하세요.")
    password = getpass.getpass("직접 정한 비밀번호 (입력 내용 숨김): ")
    repeated = getpass.getpass("비밀번호 확인: ")
    if password != repeated:
        raise SystemExit("비밀번호가 일치하지 않습니다. 변경하지 않았습니다.")
    encoded = password.encode("utf-8")
    if not encoded or len(encoded) > 72:
        raise SystemExit("비밀번호는 비어 있지 않아야 하며 UTF-8 기준 72바이트 이하여야 합니다.")
    password_hash = bcrypt.hashpw(encoded, bcrypt.gensalt(rounds=12, prefix=b"2a")).decode()
    del password, repeated, encoded
    # Stop first: AdGuard writes its own config when stopping.
    compose("stop", "adguardhome")
    original = CONFIG.read_bytes()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    backups = ROOT / "backups"
    backups.mkdir(mode=0o700, exist_ok=True)
    backup = backups / f"AdGuardHome.before-admin-{stamp}.yaml"
    try:
        atomic_write(backup, original)
        config = yaml.safe_load(original)
        config["users"] = [{"name": username, "password": password_hash}]
        atomic_write(CONFIG, yaml.safe_dump(config, sort_keys=False, allow_unicode=True).encode())
        compose("run", "--rm", "--no-deps", "adguardhome", "--check-config",
                "-c", "/opt/adguardhome/conf/AdGuardHome.yaml", "-w", "/opt/adguardhome/work")
        compose("up", "-d", "adguardhome")
    except BaseException:
        atomic_write(CONFIG, original)
        compose("up", "-d", "adguardhome")
        raise
    print("관리자 계정을 설정했습니다. http://192.168.0.3:3000 에서 방금 정한 계정으로 로그인하세요.")
    print("기존 설정 백업:", backup)

if __name__ == "__main__":
    main()
