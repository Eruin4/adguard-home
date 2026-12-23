# eruinserver AdGuard Home — LAN and Tailscale DNS filter


> **2026-12-06 primary move**: the AdGuard **primary is the miniPC `.5`**. Edit policy at **http://192.168.0.5:3000**
> (anything changed in the .3 admin page is overwritten at the next sync). `.3`'s `adguard-secondary-sync.timer` (15 min)
> **pulls** `.5`'s configuration with `sync-from-primary.py` and applies it, keeping `.3`'s DNS bindings, allowed clients, and admin address.
> The forced command of `.5`'s sync key is `export-primary.py` (configuration output only). `.3` blocks incoming SSH from the LAN with lan_guard, so the pull approach was chosen.
> Retired: `.3 sync-secondary.py.retired-20261206`, `.5 apply-primary.py.retired-20261206`. Backups: `.5 ~/.ssh/authorized_keys.bak-20261206`,
> `.3 ~/.local/state/unit-backup-20261206/adguard-secondary-sync.service`. Copy of the primary's source: `minipc/adguard-primary/export-primary.py`.

> **2026-12-06**: the miniPC secondary instance also listens on Tailscale `100.64.0.12:53` (the second tailnet-wide DNS address had been refusing connections until then).
> The sync receiver `.5:~/project/adguard-home/apply-primary.py` pins `bind_hosts=[192.168.0.5, 100.64.0.12]` and
> `allowed_clients=[192.168.0.0/24, 100.64.0.0/10]` (backup `apply-primary.py.bak-20261206`).
> Boot order: `/etc/systemd/system/adguardhome.service.d/50-after-tailscale.conf` (After=tailscaled).

The old JSON and output logs in `evidence/` were removed when cleaning up one-off outputs. The results below are records of what was observed at the time; the installation, diagnostic, and regression-check tools are kept. Rerunning the verification tools generates the result files they support anew.

## miniPC secondary DNS — 2026-11-08

The main server's DNS is kept, and a LAN-only secondary instance was added on the miniPC at `192.168.0.5:53` UDP/TCP.
The secondary admin page is `http://192.168.0.5:3000`, and its admin account, filters, and rules started out identical to the main server's.

The main server's `adguard-secondary-sync.timer` syncs the configuration every 15 minutes. Policy is edited on the main server.
The miniPC's listening IPs and LAN-only access policy are preserved during sync, and query logs and statistics are not replicated.
Each instance updates its own filter files, and if the main server fails the secondary keeps running independently with the last policy.

```bash
systemctl --user status adguard-secondary-sync.timer
systemctl --user start adguard-secondary-sync.service
journalctl --user -u adguard-secondary-sync.service
```

For redundancy, actual LAN clients must be registered to use `.3` as primary DNS and `.5` as secondary DNS.
The DNS settings of the router and other LAN devices were not changed automatically. On the miniPC itself, both addresses were registered with Netplan.
~~The miniPC was not registered with Tailscale~~ — since 2026-11-17 the miniPC is also on the tailnet (`100.64.0.12`, exit node).
The existing primary DNS installation details are below.


Installed: 2026-10-28. AdGuard Home v0.107.79, pinned by the SHA256 digest of the official image.

| Item | Setting |
|---|---|
| Install location | `/home/eruin/project/adguard-home` |
| Compose | `/home/eruin/project/adguard-home/compose.yaml` |
| Config / data | `conf/AdGuardHome.yaml` / `work/` — kept across container replacement |
| LAN | `enp2s0`, **192.168.0.3/24** |
| Static IP check | `ConfigSource: static` for that address in `networkctl --json=short status enp2s0`; applied file `/run/systemd/network/10-netplan-enp2s0.network` |
| DNS | **192.168.0.3:53 UDP and TCP** |
| Tailscale DNS | **100.64.0.11:53 UDP and TCP** |
| Owner's phone | Tailscale **100.64.0.13**, NX769J |
| Admin page | **http://192.168.0.3:3000** — LAN only |
| Upstream | Cloudflare **1.1.1.1**, **1.0.0.1**, plain DNS on port 53 |
| Active filter | **AdGuard DNS filter**, ID 1, https://adguardteam.github.io/HostlistsRegistry/assets/filter_1.txt |
| Inactive default list | AdAway Default Blocklist, ID 2 — not enabled |
| Filter updates / logs | lists updated every 24 hours, query log kept 7 days |
| Autostart | `restart: unless-stopped`; Docker service starts automatically at boot |

The initial scope was two devices, a PC and a phone; later the owner allowed **applying the DNS filter to all Tailscale devices**.
The allowed DNS sources are LAN `192.168.0.0/24` and Tailscale IPv4 `100.64.0.0/10`.
On the LAN only the two devices set this DNS manually; other LAN devices can also use it if they set it themselves.
The router's DHCP/DNS and other devices' settings were not changed directly.
The server's own `systemd-resolved` keeps running on the existing `127.0.0.53:53` and `127.0.0.54:53`.

Compose uses the Linux host network, but DNS binds **only to 192.168.0.3 and 100.64.0.11**.
The admin UI binds **only to 192.168.0.3:3000** and does not listen on port 3000 of the Tailscale address.
No Docker port publishing or new NAT rules are used. The UI address is also pinned with a runtime option.
The container runs as UID/GID 1000:1000 and is granted only `NET_BIND_SERVICE`.
DHCP server, DoH/DoT/DoQ/DNSCrypt listeners, HTTP DoH, reverse proxy, and a public domain are not used.
Parental control, Safe Search, and additional aggressive lists are disabled.
Only DNS queries go through the server. Web, video, and app data traffic flows directly between the device and the internet.

## Tailscale — use on cellular and outside Wi-Fi

The server's Tailscale DNS listener is in place. UDP and TCP lookups and ad blocking on both addresses were verified from the server.
After that, the owner applied the admin console settings. **At 22:50 KST the global DNS was rolled out as `100.64.0.11`, and
9 DNS queries from the phone `100.64.0.13` were confirmed to actually arrive within the last 5 minutes.**
At the time of the check there were 0 block records for that phone; ad blocking on the server address was verified separately.
The server logs cannot tell whether the phone was on Wi-Fi or cellular.
Whether the phone's DNS queries actually arrived was confirmed at the time.
The admin console settings were applied by the owner directly; this session has no connector for editing that console.

1. Open the [Tailscale DNS admin console](https://login.tailscale.com/admin/dns).
2. Under **Nameservers → Add nameserver → Custom**, add the server address **100.64.0.11**.
   Do not enter the phone address `100.64.0.13` or the LAN address `192.168.0.3`.
3. Save it as a **Global nameserver**, with **Restrict to domain / Split DNS turned off**.
4. **Turn on Override DNS servers / Override local DNS.**
   Keep the existing MagicDNS, restricted-domain DNS such as `ts.net`, and search domains.
   The global nameservers were empty when checked, so there is no existing global DNS to delete.
   Adding plain Cloudflare/Google DNS alongside would let queries bypass the filter, so do not add them.
   An overseas VPN exit node setup was added later. **To keep AdGuard while using an exit node**,
   turn on **⋯ → Edit → Use with exit node** for the `100.64.0.11` nameserver.
5. In the phone's Tailscale app, turn on **Use Tailscale DNS settings**.
   Set Android **Private DNS to off**, and also turn off the browser's secure DNS/DoH.
6. **When using DNS only, leave Exit node set to None.** There is no need to select an exit node to use the DNS.
   When using the separately installed phone-only overseas VPN, select `miniserver` (miniPC).
   On 2026-11-17 only the VPN path moved to the miniPC; `eruinserver` is the regular home-line exit node.
   The related settings and verification are recorded in `/home/eruin/project/minipc/phone-vpn/README.md`.
   The server already advertised as an exit node, but this work did not add that or change routing.
7. Turn off the phone's Wi-Fi, turn on cellular data, check the Tailscale connection, and open a web page.
8. In the admin page on the home LAN → **Query Log**, check the queries and block records from client **100.64.0.13**.
   Android may show the DNS address as `100.100.100.100`, which is fine. That is Tailscale's internal DNS,
   which forwards to the global nameserver `100.64.0.11`.

The global DNS applies to devices that have Tailscale on and allow **Use Tailscale DNS**.
With Tailscale off, this DNS cannot be used on cellular. The path of regular internet traffic such as web and video is not changed.
Devices shared from another tailnet, or devices with separate restrictive policies, may need DNS access allowed additionally.
If adding an access policy, keep the existing policy and allow only `udp:53` and `tcp:53` to the target `100.64.0.11`.

This work did not add UFW rules for the Tailscale listener. If real phone connections fail, first check the kernel's
`UFW BLOCK` log. Only if blocking is confirmed, allow it **limited to tailscale0 and the DNS port** as below.

```bash
sudo ufw allow in on tailscale0 from 100.64.0.0/10 to 100.64.0.11 port 53 proto udp
sudo ufw allow in on tailscale0 from 100.64.0.0/10 to 100.64.0.11 port 53 proto tcp
```

The previous configuration was backed up to `backups/AdGuardHome.before-tailscale-20261028T134541.823890Z.yaml`.
**To revert only the Tailscale extension**, return Override DNS in the admin console to its original state (no existing global resolver),
remove the added `100.64.0.11` global nameserver, then stop AdGuard, restore this backup to the config file, and start it again.
If the admin account or filter settings were changed separately afterwards, instead of restoring the whole backup, remove only
`100.64.0.11` from `dns.bind_hosts` and only `100.64.0.0/10` from `dns.allowed_clients`. Keep the LAN settings.

## LAN firewall allow — cause of the 2026-10-28 timeouts confirmed

DNS verification inside the server passed, but the existing UFW turned out to be blocking the PC's actual LAN queries.
Kernel log: `[UFW BLOCK] IN=enp2s0 SRC=192.168.0.2 DST=192.168.0.3 PROTO=UDP DPT=53`.
So the initial internal test passing did not by itself confirm client access.
The owner then applied the rules below, and **from 19:29 KST the actual queries from PC 192.168.0.2 were confirmed in the AdGuard log.**
Both a normal upstream lookup for `example.org` and a query from the PC blocked by filter ID 1 were confirmed.
The PC's LAN queries were confirmed to arrive. Whether the smartphone uses it must be checked separately.

`allow-lan.sh` keeps the existing UFW policy and allows only DNS 53/UDP and TCP and admin 3000/TCP,
limited to **enp2s0 / source 192.168.0.0/24 / destination 192.168.0.3**. Nothing is allowed on public addresses or IPv6.
The automatic run did not apply because there was no terminal for admin authentication; the owner later ran it from the server terminal.
The command to recreate the same state is as follows.

```bash
sudo bash /home/eruin/project/adguard-home/allow-lan.sh
```

Then run `nslookup example.org 192.168.0.3` and `nslookup doubleclick.net 192.168.0.3` on Windows.
After the lookups that name the server succeed, also check `nslookup example.org` without the server address.
Also check the PC's queries in the query log of the admin page.

## First: the owner sets up the admin account

No password was generated and no default password was set.
The current `setup-required` entry uses a lock marker `!` instead of a bcrypt hash, so **login is impossible**.
It is not a usable password. Admin API access without authentication was confirmed to be rejected with HTTP 401.
Changing it to `users: []` turns authentication off, so do not do that.

Run this in the server terminal. Do not send the password in chat.

```bash
cd /home/eruin/project/adguard-home
python3 set-admin.py
```

Enter a username and a password of your choice. The password is not shown on screen while typing.
The tool briefly stops only this AdGuard container, saves the bcrypt hash of the entered password, and starts it again.
The existing configuration is backed up to `backups/` with permissions 600. No other services are restarted.
Then log in at http://192.168.0.3:3000 with the account you just set.
This installation applied its settings in advance, so there is no need to run the web setup wizard again.
You can also check only whether the tool is ready with: `python3 set-admin.py --check`.

## Record before changes

On both devices, record or screenshot whether DNS was automatic or manual, the DNS addresses, and the browser's secure DNS setting.
On Android, also record the Wi-Fi IP settings (DHCP/static), device IP, gateway, prefix length, and Private DNS setting.
The original settings were not read or changed from the server, so their values were not guessed in this document.

## Main Windows PC

1. While connected to the home LAN, run `Win + R` → `ncpa.cpl`.
2. The Ethernet or Wi-Fi adapter in use → right-click **Properties** → **Internet Protocol Version 4 (TCP/IPv4)** → **Properties**.
3. Keep the IP address settings, such as **Obtain an IP address automatically**, as they are.
4. Change only DNS to **Use the following DNS server addresses**.
   - Preferred DNS: **192.168.0.3**
   - Alternate DNS: **leave empty**. Do not leave the existing alternate DNS or advanced DNS list entries either.
5. If Windows settings show a DNS encryption option, choose **Unencrypted/Off** for this address.
6. Also turn off the browser DoH setting below, then run this in Command Prompt.

```bat
ipconfig /flushdns
nslookup example.org
nslookup doubleclick.net
```

The DNS server address in `nslookup` must be `192.168.0.3`. If the server name is `Unknown`, that is fine as long as the address is right.
A regular domain should return its normal IP, and `doubleclick.net` should return **0.0.0.0**.
The command below, which names a specific server, is for testing the server. **To check the system DNS setting, leave out the address** as in the commands above.

```bat
nslookup doubleclick.net 192.168.0.3
```

## Android smartphone — home Wi-Fi only

1. Record the original value of **Settings → Connections/Network & internet → Private DNS** and set it to **Off**.
   This installation has no DoT, so do not enter `192.168.0.3` in the Private DNS provider hostname field.
2. Go to **Wi-Fi → the connected home Wi-Fi → gear/edit → Advanced/More**. Menu names differ by manufacturer.
3. If DNS can be edited separately, change only DNS. **On devices where DNS only appears after switching IP settings from DHCP to static**,
   record and keep the existing device IP, gateway, and network prefix length. Do not change the device IP to the server address `192.168.0.3`.
   If the Wi-Fi IP is kept static, make sure that address does not collide with DHCP assignments to other devices.
4. **DNS 1: 192.168.0.3**, **DNS 2: leave empty**. If DNS 2 is required, **enter 192.168.0.3 again**.
   Leaving a public DNS or the router address as secondary DNS can let some queries bypass the filter.
5. After saving, turn Wi-Fi off and on, and turn off the browser's secure DNS as below.
6. Check that the smartphone's queries arrive in the AdGuard admin page's **Query Log**.

The manual Wi-Fi DNS above applies only on the home Wi-Fi. On cellular and other Wi-Fi networks, use the Tailscale procedure above.
This installation is IPv4 only. If the PC/phone also gets a separate IPv6 DNS from the router, queries can bypass the filter, so
check the actual query log and the client's DNS list. Settings that force-block IPv6 or apps' own DNS are out of scope for this work.

## Turning off DoH (secure DNS) in browsers — PC and smartphone

- **Chrome**: Settings → Privacy and security → Security → **turn off Use secure DNS**.
  On PC it can be found at `chrome://settings/security`.
- **Edge**: search Settings for **secure DNS** and turn it off.
- **Firefox**: Settings → Privacy & Security → **DNS over HTTPS → Off**.
- After changing the setting, fully quit the browser and reopen it. Previous ad/domain responses may remain in the cache.

## Install · start · status · verification

The configuration and data are already installed at the paths above. To recreate:

```bash
cd /home/eruin/project/adguard-home
docker compose config --quiet
docker compose pull
docker compose run --rm --no-deps adguardhome --check-config -c /opt/adguardhome/conf/AdGuardHome.yaml -w /opt/adguardhome/work
docker compose up -d
docker compose ps
docker compose logs --tail 50
python3 verify.py
```

`verify.py` checks the LAN/Tailscale address bindings, static IP, UDP/TCP responses, ad A/AAAA blocking, authentication, query log,
and the state of existing services, and saves the actual output to `evidence/verification.txt`.
Verification by querying the Tailscale address from the server itself must be kept distinct from verification by a real phone connected over cellular.
Without rebooting the server, it was verified that the settings and filters persist after a container restart.
After an explicit `docker compose stop/down`, it must be started again with `docker compose up -d`.

## Upgrades

First check the official stable release and the Docker installation instructions. The current Compose file is pinned down to the digest, so `pull` alone does not change the version.

1. Run `umask 077` in this directory.
2. Run `docker compose stop adguardhome`, then back up with `tar -czf backup-before-upgrade.tar.gz compose.yaml conf work`.
   For the next upgrade, add the date to the filename so the previous backup is not overwritten.
3. Pull the image of the desired official stable version with `docker pull adguard/adguardhome:버전` (version).
   Check its digest with `docker image inspect adguard/adguardhome:버전 --format '{{index .RepoDigests 0}}'`.
4. Change `image:` in `compose.yaml` to that version and digest. Keep the LAN bindings and existing network settings.
5. Run the configuration check command above, then verify with `docker compose up -d` and `python3 verify.py`.
6. If it fails, stop AdGuard, restore the backed-up Compose file and data, and run `docker compose up -d`.

## Rollback

To avoid DNS outages, first return both clients' settings to their originals.
If the Tailscale global DNS was also applied, **restore the global nameserver and Override DNS to their originals first**, then stop the server.

- Windows: if DNS was originally automatic, set **Obtain DNS server address automatically**; if it was manual, restore the recorded addresses.
  Run `ipconfig /flushdns` and reopen the browser.
- Android: if it was originally DHCP, restore **IP settings → DHCP** for that home Wi-Fi.
  If it was originally static, restore the recorded IP/DNS settings. Also return Private DNS and browser DoH to their recorded original values.

Stop and remove the container on the server:

```bash
cd /home/eruin/project/adguard-home
docker compose down
```

`conf/`, `work/`, and the documents remain. The server's existing DNS and other services were not changed, so there is no server network restore work.
To also remove the UFW rules added this time with `allow-lan.sh`, run the following in the server terminal.

```bash
sudo ufw delete allow in on enp2s0 from 192.168.0.0/24 to 192.168.0.3 port 53 proto udp
sudo ufw delete allow in on enp2s0 from 192.168.0.0/24 to 192.168.0.3 port 53 proto tcp
sudo ufw delete allow in on enp2s0 from 192.168.0.0/24 to 192.168.0.3 port 3000 proto tcp
```

## Official references

- [AdGuard Docker installation](https://adguard-dns.io/kb/adguard-home/docker/)
- [AdGuard configuration options](https://github.com/AdguardTeam/AdGuardHome/wiki/Configuration)
- [v0.107.79 release](https://github.com/AdguardTeam/AdGuardHome/releases/tag/v0.107.79)
- [Chrome secure DNS settings](https://support.google.com/chrome/answer/10468685)
- [Firefox DoH settings](https://support.mozilla.org/en-US/kb/dns-over-https)
- [Tailscale DNS settings](https://tailscale.com/docs/reference/dns-in-tailscale)
- [Tailscale client DNS preference settings](https://tailscale.com/docs/features/client/manage-preferences)
