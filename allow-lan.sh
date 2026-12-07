#!/bin/bash
# Run as root. Add only AdGuard's inbound LAN rules; preserve existing policy.
set -euo pipefail
test "$(id -u)" -eq 0
/usr/sbin/ufw status verbose
/usr/sbin/ufw allow in on enp2s0 from 192.168.0.0/24 to 192.168.0.3 port 53 proto udp comment 'AdGuard LAN DNS UDP'
/usr/sbin/ufw allow in on enp2s0 from 192.168.0.0/24 to 192.168.0.3 port 53 proto tcp comment 'AdGuard LAN DNS TCP'
/usr/sbin/ufw allow in on enp2s0 from 192.168.0.0/24 to 192.168.0.3 port 3000 proto tcp comment 'AdGuard LAN admin'
/usr/sbin/ufw status verbose
