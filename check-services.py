#!/usr/bin/env python3
"""Read-only snapshots of existing services; run before and after deployment."""
import json
import socket
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

TARGETS = {
    "KingoGPT": ("127.0.0.1", 8000, "/health"),
    "home_voice_server": ("127.0.0.1", 8001, "/"),
    "antigrid-port": ("192.168.0.3", 8080, "/"),
    "Pelican": ("192.168.0.3", 8090, "/"),
    "Tuya": ("127.0.0.1", 8091, "/"),
    "VTuber-chat": ("127.0.0.1", 12393, "/"),
    "SSH": ("100.75.87.16", 8766, None),
    "server-status": ("127.0.0.1", 8088, "/health"),
}

def snapshot():
    data = {"time": datetime.now(timezone.utc).isoformat(), "services": {}}
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for name, (host, port, path) in TARGETS.items():
        result = {"host": host, "port": port, "tcp": False}
        try:
            with socket.create_connection((host, port), timeout=3):
                result["tcp"] = True
        except OSError as error:
            result["error"] = str(error)
        if result["tcp"] and path:
            try:
                with opener.open(f"http://{host}:{port}{path}", timeout=5) as response:
                    result["http"] = response.status
            except urllib.error.HTTPError as error:
                result["http"] = error.code
            except Exception as error:
                result["http_error"] = str(error)
        data["services"][name] = result
    data["containers"] = [json.loads(line) for line in subprocess.check_output(
        ["docker", "ps", "--no-trunc", "--format", "{{json .}}"], text=True
    ).splitlines()]
    data["resolved"] = subprocess.check_output([
        "systemctl", "show", "systemd-resolved.service", "-p", "ActiveState", "-p", "MainPID"
    ], text=True).strip()
    return data

if __name__ == "__main__":
    output = Path(sys.argv[1])
    data = snapshot()
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    for name, status in data["services"].items():
        print(name, json.dumps(status, ensure_ascii=False))
    print("systemd-resolved:", data["resolved"].replace("\n", ", "))
    if len(sys.argv) > 2:
        baseline = json.loads(Path(sys.argv[2]).read_text())
        failures = []
        for name, before in baseline["services"].items():
            after = data["services"][name]
            if before["tcp"] and not after["tcp"]:
                failures.append(f"{name}: TCP stopped responding")
            if "http" in before and before["http"] != after.get("http"):
                failures.append(f"{name}: HTTP status changed")
        current = {c["ID"]: c for c in data["containers"]}
        for container in baseline["containers"]:
            if container["ID"] not in current:
                failures.append(f"{container['Names']}: original container is no longer running")
        if baseline["resolved"] != data["resolved"]:
            failures.append("systemd-resolved state or PID changed")
        print("Baseline comparison:", "PASS" if not failures else failures)
        sys.exit(bool(failures))
