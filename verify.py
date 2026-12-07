#!/usr/bin/env python3
"""Record private LAN/Tailscale DNS, admin authentication and service checks."""
import argparse
import json
from pathlib import Path
import socket
import subprocess
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"
lines = []

def emit(value):
    print(value)
    lines.append(value)

def command(args):
    result = subprocess.run(args, cwd=ROOT, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT)
    emit("$ " + " ".join(args) + "\n" + result.stdout.rstrip())
    result.check_returncode()
    return result.stdout

def verify_secondary():
    """Check the miniPC DNS service directly from a LAN client."""
    for transport in ("+notcp", "+tcp"):
        base = ["dig", "@192.168.0.5", "+time=3", "+tries=1", transport]
        result = command([*base, "example.org", "A"])
        if "status: NOERROR" not in result or "ANSWER: 0" in result or "ANSWER:" not in result:
            raise RuntimeError(f"Secondary DNS failed to resolve a regular name ({transport})")
        result = command([*base, "doubleclick.net", "A", "+short"])
        if result.strip() != "0.0.0.0":
            raise RuntimeError(f"Secondary DNS did not apply the expected filter ({transport})")
    emit("Secondary DNS resolves and filters over UDP and TCP.")


def verify():
    import yaml

    config = yaml.safe_load((ROOT / "conf/AdGuardHome.yaml").read_text())
    assert config["dns"]["bind_hosts"] == ["192.168.0.3", "100.75.87.16"]
    assert set(config["dns"]["allowed_clients"]) == {"192.168.0.0/24", "100.64.0.0/10"}
    assert config["http"]["address"] == "192.168.0.3:3000"
    assert config["dns"]["upstream_dns"] == ["1.1.1.1", "1.0.0.1"]
    assert [f["id"] for f in config["filters"] if f["enabled"]] == [1]
    assert not config["dhcp"]["enabled"] and not config["tls"]["enabled"]
    assert not config["http"]["doh"]["insecure_enabled"]
    assert config["users"], "Authentication must remain enabled"
    address = json.loads(command(["networkctl", "--json=short", "status", "enp2s0"]))
    assert any(a["Address"] == [192, 168, 0, 3] and a["ConfigSource"] == "static"
               for a in address["Addresses"])
    # Compose returning 'Started' precedes filter loading and DNS readiness.
    deadline = time.monotonic() + 20
    while True:
        try:
            with socket.create_connection(("192.168.0.3", 53), timeout=0.5):
                break
        except OSError:
            if time.monotonic() >= deadline:
                raise RuntimeError("AdGuard DNS was not ready within 20 seconds")
            time.sleep(0.25)
    listeners = command(["ss", "-lntu", "( sport = :53 or sport = :3000 )"])
    (EVIDENCE / "dns-listeners.txt").write_text(listeners)
    for line in listeners.splitlines()[1:]:
        local = line.split()[4]
        assert not local.startswith(("0.0.0.0:", "[::]:", "*:")), local
    for transport in ([], ["+tcp"]):
        output = command(["dig", "@192.168.0.3", "example.org", "A", "+time=3", "+tries=1", *transport])
        assert "status: NOERROR" in output and "ANSWER: 0" not in output
    output = command(["dig", "@192.168.0.3", "doubleclick.net", "A", "+time=3", "+tries=1"])
    assert "0.0.0.0" in output and "status: NOERROR" in output
    output = command(["dig", "@192.168.0.3", "doubleclick.net", "AAAA", "+time=3", "+tries=1"])
    assert "status: NOERROR" in output and "\t::" in output
    for transport in ([], ["+tcp"]):
        output = command(["dig", "@100.75.87.16", "example.org", "A", "+time=3", "+tries=1", *transport])
        assert "status: NOERROR" in output and "ANSWER: 0" not in output
    output = command(["dig", "@100.75.87.16", "doubleclick.net", "A", "+time=3", "+tries=1"])
    assert "0.0.0.0" in output and "status: NOERROR" in output
    # Another query also flushes a possible one-entry query-log buffer.
    command(["dig", "@192.168.0.3", "example.org", "A", "+short", "+time=3", "+tries=1"])
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        opener.open("http://192.168.0.3:3000/control/status", timeout=3)
        raise AssertionError("Admin API accepted an unauthenticated request")
    except urllib.error.HTTPError as error:
        assert error.code == 401
        emit("Unauthenticated admin API: HTTP 401")
    for host in ("127.0.0.1", "100.75.87.16"):
        try:
            with socket.create_connection((host, 3000), timeout=2):
                raise AssertionError(f"Admin UI unexpectedly reachable on {host}:3000")
        except (ConnectionRefusedError, TimeoutError, OSError):
            emit(f"Admin UI {host}:3000: no TCP connection")
    for _ in range(20):
        entries = [json.loads(line) for line in (ROOT / "work/data/querylog.json").read_text().splitlines()]
        normal = [e for e in entries if e.get("QH") == "example.org"]
        blocked = [e for e in entries if e.get("QH") == "doubleclick.net" and e.get("Result", {}).get("IsFiltered")]
        if normal and blocked:
            break
        time.sleep(0.2)
    assert normal and blocked, "Expected queries missing from the AdGuard query log"
    excerpts = []
    for entry in (normal[-1], blocked[-1]):
        excerpt = {key: entry[key] for key in ("T", "QH", "QT", "IP", "Upstream", "Result") if key in entry}
        excerpts.append(excerpt)
        emit("AdGuard query log: " + json.dumps(excerpt, ensure_ascii=False))
    (EVIDENCE / "querylog-excerpts.json").write_text(json.dumps(excerpts, indent=2) + "\n")
    inspect = json.loads(subprocess.check_output(["docker", "inspect", "eruin-adguardhome"], text=True))[0]
    assert inspect["State"]["Running"]
    assert inspect["HostConfig"]["RestartPolicy"]["Name"] == "unless-stopped"
    assert inspect["HostConfig"]["NetworkMode"] == "host"
    assert not inspect["HostConfig"]["PortBindings"]
    emit("Container: running; restart=unless-stopped; network=host; published ports=none; user=" + inspect["Config"]["User"])
    assert command(["systemctl", "is-enabled", "docker"]).strip() == "enabled"
    command(["python3", "check-services.py", "evidence/services-after.json", "evidence/services-before.json"])
    emit("ALL CHECKS PASSED. No server reboot performed.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--secondary-only", action="store_true",
                        help="query the miniPC directly without local server state or credentials")
    if parser.parse_args().secondary_only:
        verify_secondary()
    else:
        try:
            verify()
        finally:
            (EVIDENCE / "verification.txt").write_text("\n\n".join(lines) + "\n")
