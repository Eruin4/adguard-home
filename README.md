# eruinserver AdGuard Home — LAN 및 Tailscale DNS 필터

`evidence/`의 과거 JSON·출력 로그는 일회성 산출물 정리에서 제거했다. 아래 결과는 당시 관측 기록이며, 설치·진단·회귀 검사 도구는 유지한다. 검증 도구를 다시 실행하면 지원하는 결과 파일을 새로 생성한다.

## miniPC 보조 DNS — 2026-11-08

본 서버의 DNS는 유지하며 miniPC `192.168.0.5:53` UDP/TCP에 LAN 전용 보조 인스턴스를 추가했다.
보조 관리 화면은 `http://192.168.0.5:3000`이며 관리 계정·필터·규칙은 본 서버와 동일하게 시작했다.

본 서버의 `adguard-secondary-sync.timer`가 15분마다 설정을 동기화한다. 정책은 본 서버에서 수정한다.
miniPC의 수신 IP 및 LAN 전용 접근 정책은 동기화 때도 보존하며, 쿼리 로그·통계는 복제하지 않는다.
필터 파일은 각 인스턴스가 갱신하고 본 서버 장애 시에도 보조는 마지막 정책으로 독립 동작한다.

```bash
systemctl --user status adguard-secondary-sync.timer
systemctl --user start adguard-secondary-sync.service
journalctl --user -u adguard-secondary-sync.service
```

실제 LAN 클라이언트가 기본 DNS `.3` / 보조 DNS `.5`를 사용하도록 등록해야 이중화된다.
공유기 및 다른 LAN 기기의 DNS 설정은 자동 변경하지 않았다. miniPC 자체에는 두 주소를 Netplan으로 등록했다.
miniPC는 Tailscale에 등록하지 않았고 해당 데몬은 중지했다. 기존 본 서버의 Tailscale DNS는 유지한다.
기존 주 DNS 설치 정보는 아래와 같다.


설치일: 2026-10-28. AdGuard Home v0.107.79, 공식 이미지의 SHA256 digest로 고정.

| 항목 | 설정 |
|---|---|
| 설치 위치 | `/home/eruin/project/adguard-home` |
| Compose | `/home/eruin/project/adguard-home/compose.yaml` |
| 설정 / 데이터 | `conf/AdGuardHome.yaml` / `work/` — 컨테이너 교체 후에도 유지 |
| LAN | `enp2s0`, **192.168.0.3/24** |
| 고정 IP 확인 | `networkctl --json=short status enp2s0`의 해당 주소 `ConfigSource: static`; 적용 파일 `/run/systemd/network/10-netplan-enp2s0.network` |
| DNS | **192.168.0.3:53 UDP 및 TCP** |
| Tailscale DNS | **100.75.87.16:53 UDP 및 TCP** |
| 소유자 휴대폰 | Tailscale **100.94.121.104**, NX769J |
| 관리 화면 | **http://192.168.0.3:3000** — LAN 전용 |
| 업스트림 | Cloudflare **1.1.1.1**, **1.0.0.1**, 일반 DNS 53번 |
| 활성 필터 | **AdGuard DNS filter**, ID 1, https://adguardteam.github.io/HostlistsRegistry/assets/filter_1.txt |
| 비활성 기본 목록 | AdAway Default Blocklist, ID 2 — 활성화하지 않음 |
| 필터 갱신 / 로그 | 24시간마다 목록 갱신, 쿼리 로그 7일 보관 |
| 자동 시작 | `restart: unless-stopped`; Docker 서비스 부팅 자동 시작 활성화 |

최초 범위는 PC·휴대폰 두 기기였으며, 이후 소유자가 **Tailscale 기기 전체에 DNS 필터 적용**을 허용했다.
DNS 허용 출발지는 LAN `192.168.0.0/24` 및 Tailscale IPv4 `100.64.0.0/10`이다.
LAN은 두 기기만 수동 DNS를 지정하며, 다른 LAN 기기도 스스로 이 DNS를 지정하면 사용할 수 있다.
라우터 DHCP/DNS와 다른 기기 설정은 직접 변경하지 않았다.
서버 자체의 `systemd-resolved`는 기존 `127.0.0.53:53` 및 `127.0.0.54:53`에서 계속 동작한다.

Compose는 Linux host 네트워크를 사용하되, DNS는 **192.168.0.3 및 100.75.87.16에만** 바인딩한다.
관리 UI는 **192.168.0.3:3000에만** 바인딩하며 Tailscale 주소의 3000번에는 수신하지 않는다.
Docker 포트 공개 및 새 NAT 규칙은 사용하지 않는다. UI 주소는 실행 옵션으로도 고정한다.
컨테이너는 UID/GID 1000:1000으로 실행하며 `NET_BIND_SERVICE`만 부여한다.
DHCP 서버, DoH/DoT/DoQ/DNSCrypt 수신, HTTP DoH, reverse proxy, 공인 도메인 연결은 사용하지 않는다.
자녀 보호·Safe Search·추가 공격적 목록은 비활성화했다.
DNS 질의만 서버를 거친다. 웹·영상·앱 데이터 트래픽은 기기와 인터넷 사이에서 직접 흐른다.

## Tailscale — 셀룰러 및 외부 Wi-Fi에서 사용

서버의 Tailscale DNS 수신은 적용 완료했다. 서버에서 두 주소의 UDP·TCP 조회와 광고 차단을 검증했다.
이후 소유자가 관리 콘솔 설정을 적용했다. **22:50 KST에 전역 DNS가 `100.75.87.16`으로 배포됐고,
휴대폰 `100.94.121.104`에서 최근 5분 동안 9건의 DNS 질의가 실제 도달한 것을 확인했다.**
확인 시점의 해당 휴대폰 차단 기록은 0건이며, 서버 주소에서 광고 차단 동작은 별도로 검증 완료했다.
휴대폰의 Wi-Fi/셀룰러 전환 상태 자체는 서버 로그로 구분할 수 없다.
당시 휴대폰의 실제 DNS 도달 여부를 확인했다.
관리 콘솔의 설정은 소유자가 직접 적용했으며, 이 세션에는 해당 콘솔 수정용 연결 도구가 없다.

1. [Tailscale DNS 관리 콘솔](https://login.tailscale.com/admin/dns)을 연다.
2. **Nameservers → Add nameserver → Custom**에서 서버 주소 **100.75.87.16**을 추가한다.
   휴대폰 주소 `100.94.121.104`나 LAN 주소 `192.168.0.3`을 넣지 않는다.
3. 특정 도메인용 **Restrict to domain / Split DNS는 끈 상태**로, **Global nameserver**로 저장한다.
4. **Override DNS servers / Override local DNS를 켠다.**
   기존 MagicDNS, `ts.net` 등 제한 도메인 DNS 및 검색 도메인은 유지한다.
   현재 확인한 전역 nameserver는 비어 있었으므로 기존 전역 DNS를 삭제할 필요는 없다.
   일반 Cloudflare/Google DNS를 함께 추가하면 필터를 우회할 수 있으므로 추가하지 않는다.
   이후 해외 VPN Exit Node 구성도 추가했다. **Exit Node를 사용할 때도 AdGuard를 유지하려면**
   `100.75.87.16` nameserver의 **⋯ → Edit → Use with exit node**를 켜야 한다.
5. 휴대폰 Tailscale 앱에서 **Use Tailscale DNS settings / Tailscale DNS 사용**을 켠다.
   Android **Private DNS는 사용 안 함**, 브라우저 보안 DNS/DoH도 끈다.
6. **DNS만 사용할 때는 Exit node를 None / 사용 안 함**으로 둔다. DNS를 쓰기 위해 exit node를 선택할 필요가 없다.
   별도로 설치한 휴대폰 전용 해외 VPN을 사용할 때는 `miniserver`(miniPC)를 선택한다.
   2026-11-17에 VPN 경유만 miniPC로 이전했으며 `eruinserver`는 일반 집 회선 exit node다.
   관련 설정·검증은 `/home/eruin/project/minipc/phone-vpn/README.md`에 기록했다.
   서버에는 기존 exit-node 광고가 있었지만 이번 작업에서 추가하거나 라우팅을 변경하지 않았다.
7. 휴대폰 Wi-Fi를 끄고 셀룰러 데이터를 켠 상태에서 Tailscale 연결을 확인하고 웹페이지를 연다.
8. 집 LAN의 관리 화면 → **쿼리 로그**에서 클라이언트 **100.94.121.104**의 질의와 차단 기록을 확인한다.
   Android에 DNS 주소가 `100.100.100.100`으로 표시돼도 정상일 수 있다. 이는 Tailscale의 내부 DNS이며,
   전역 nameserver `100.75.87.16`으로 전달하는 구조이다.

Tailscale이 켜져 있고 **Use Tailscale DNS**를 허용한 기기들에 전역 DNS가 적용된다.
Tailscale을 끄면 셀룰러에서 이 DNS를 사용할 수 없다. 웹/영상 등 일반 인터넷 트래픽의 경로는 변경하지 않는다.
다른 tailnet에서 공유받은 기기나 별도 제한 정책이 있는 기기는 DNS 접근을 추가로 허용해야 할 수 있다.
접근 정책을 추가할 경우 기존 정책을 유지하고 필요한 대상 `100.75.87.16`의 `udp:53`, `tcp:53`만 허용한다.

이번 작업에서는 Tailscale 수신용 UFW 규칙을 추가하지 않았다. 실제 휴대폰 접속이 실패하면 먼저 커널의
`UFW BLOCK` 로그를 확인한다. 차단이 확인된 경우에만 아래처럼 **tailscale0 및 DNS 포트에 한정**하여 허용한다.

```bash
sudo ufw allow in on tailscale0 from 100.64.0.0/10 to 100.75.87.16 port 53 proto udp
sudo ufw allow in on tailscale0 from 100.64.0.0/10 to 100.75.87.16 port 53 proto tcp
```

기존 설정은 `backups/AdGuardHome.before-tailscale-20261028T134541.823890Z.yaml`에 백업했다.
**Tailscale 확장만 되돌릴 때**는 관리 콘솔에서 Override DNS를 원래 상태(기존 전역 resolver 없음)로 돌리고
추가한 `100.75.87.16` 전역 nameserver를 제거한 뒤, AdGuard를 중지하고 이 백업을 설정 파일에 복원해 다시 시작한다.
이후 별도로 바꾼 관리자 계정이나 필터 설정이 있다면, 전체 백업 복원 대신 `dns.bind_hosts`에서
`100.75.87.16`만, `dns.allowed_clients`에서 `100.64.0.0/10`만 제거한다. LAN 설정은 유지한다.

## LAN 방화벽 허용 — 2026-10-28 타임아웃 원인 확인

서버 내부의 DNS 검증은 통과했지만, 기존 UFW가 PC의 실제 LAN 질의를 차단하는 것이 확인됐다.
커널 로그: `[UFW BLOCK] IN=enp2s0 SRC=192.168.0.2 DST=192.168.0.3 PROTO=UDP DPT=53`.
따라서 최초 내부 테스트 성공만으로 클라이언트 접근까지 확인된 것은 아니었다.
이후 소유자가 아래 규칙을 적용했고, **19:29 KST 이후 PC 192.168.0.2의 실제 질의가 AdGuard 로그에 기록됨을 확인했다.**
`example.org`의 정상 업스트림 조회와 PC에서 발생한 필터 ID 1의 차단 질의를 함께 확인했다.
PC의 LAN 질의 도달을 확인했다. 스마트폰의 사용 여부는 별도로 확인해야 한다.

`allow-lan.sh`는 기존 UFW 정책을 유지하고, **enp2s0 / 출발지 192.168.0.0/24 / 목적지 192.168.0.3**에
한정하여 DNS 53/UDP·TCP와 관리자 3000/TCP만 허용한다. 공용 주소나 IPv6에는 허용하지 않는다.
자동 실행은 관리자 인증용 터미널이 없어 적용되지 않았으며, 이후 소유자가 서버 터미널에서 실행 완료했다.
같은 상태를 재구성할 때 사용하는 명령은 다음과 같다.

```bash
sudo bash /home/eruin/project/adguard-home/allow-lan.sh
```

이후 Windows에서 `nslookup example.org 192.168.0.3` 및 `nslookup doubleclick.net 192.168.0.3`을 실행한다.
직접 지정한 조회가 성공한 뒤, 서버 주소를 생략한 `nslookup example.org`도 확인한다.
접속되는 관리 화면의 쿼리 로그에서도 PC의 질의를 확인한다.

## 먼저: 소유자가 관리자 계정 설정

비밀번호를 생성하거나 기본 비밀번호를 정하지 않았다.
현재 `setup-required` 항목은 bcrypt 형식이 아닌 잠금 표시 `!`를 사용하여 **로그인 불가능**하다.
이는 사용할 수 있는 비밀번호가 아니다. 인증 없는 관리자 API 접근은 HTTP 401로 거부됨을 확인했다.
`users: []`로 바꾸면 인증이 꺼지므로 그렇게 설정하지 않는다.

서버 터미널에서 실행한다. 비밀번호를 채팅에 보내지 않는다.

```bash
cd /home/eruin/project/adguard-home
python3 set-admin.py
```

아이디와 직접 정한 비밀번호를 입력한다. 비밀번호 입력은 화면에 표시되지 않는다.
도구는 이 AdGuard 컨테이너만 잠깐 중지하고, 입력한 비밀번호의 bcrypt 해시를 저장한 뒤 다시 시작한다.
기존 설정은 `backups/`에 권한 600으로 백업한다. 다른 서비스는 재시작하지 않는다.
이후 http://192.168.0.3:3000 에서 방금 정한 계정으로 로그인한다.
이 설치는 설정을 미리 적용했으므로 웹 설치 마법사를 다시 실행할 필요가 없다.
다음 명령으로 도구의 준비 상태만 확인할 수도 있다: `python3 set-admin.py --check`.

## 변경 전 기록

두 기기에서 원래의 DNS 자동/수동 여부, DNS 주소, 브라우저 보안 DNS 설정을 기록하거나 화면을 저장한다.
Android는 Wi-Fi IP 설정(DHCP/고정), 기기 IP, 게이트웨이, 접두 길이 및 Private DNS 설정도 기록한다.
원래 설정은 서버에서 읽거나 변경하지 않았으므로 이 문서에 그 값을 추정해 넣지 않았다.

## 메인 Windows PC

1. 집 LAN에 연결된 상태에서 `Win + R` → `ncpa.cpl` 실행.
2. 사용하는 이더넷 또는 Wi-Fi 어댑터 → 우클릭 **속성** → **인터넷 프로토콜 버전 4(TCP/IPv4)** → **속성**.
3. **IP 주소 자동 받기** 등 IP 주소 설정은 기존대로 유지한다.
4. DNS만 **다음 DNS 서버 주소 사용**으로 변경한다.
   - 기본 DNS: **192.168.0.3**
   - 보조 DNS: **비워 둠**. 기존 보조 DNS와 고급 DNS 목록도 남기지 않는다.
5. Windows 설정에 DNS 암호화 옵션이 표시되면 이 주소에 대해 **암호화되지 않음/끄기**를 선택한다.
6. 아래 브라우저 DoH 설정도 끄고, 명령 프롬프트에서 실행한다.

```bat
ipconfig /flushdns
nslookup example.org
nslookup doubleclick.net
```

`nslookup`의 DNS 서버 주소가 `192.168.0.3`이어야 한다. 서버 이름이 `Unknown`이어도 주소가 맞으면 괜찮다.
일반 도메인은 정상 IP, `doubleclick.net`은 **0.0.0.0**으로 나와야 한다.
특정 서버를 지정하는 아래 명령은 서버 테스트용이다. **시스템 DNS 설정 확인은 위 명령처럼 주소를 생략**해야 한다.

```bat
nslookup doubleclick.net 192.168.0.3
```

## Android 스마트폰 — 집 Wi-Fi에만 적용

1. **설정 → 연결/네트워크 및 인터넷 → Private DNS(프라이빗 DNS)**의 원래 값을 기록하고 **사용 안 함**으로 설정한다.
   이 설치에는 DoT가 없으므로 Private DNS 제공자 호스트 이름 칸에 `192.168.0.3`을 넣지 않는다.
2. **Wi-Fi → 연결된 집 Wi-Fi → 톱니바퀴/수정 → 고급/더 보기**로 이동한다. 제조사에 따라 메뉴 이름이 다르다.
3. DNS를 별도로 편집할 수 있으면 DNS만 변경한다. **IP 설정을 DHCP에서 고정으로 바꿔야 DNS가 나타나는 기기**에서는
   기존 기기 IP·게이트웨이·네트워크 접두 길이를 기록해 유지한다. 기기 IP는 서버 주소 `192.168.0.3`으로 바꾸지 않는다.
   Wi-Fi IP를 고정으로 유지할 경우 해당 주소가 다른 기기의 DHCP 할당과 충돌하지 않는지 확인해야 한다.
4. **DNS 1: 192.168.0.3**, **DNS 2: 비워 둠**. DNS 2 입력이 필수이면 **192.168.0.3을 동일하게 입력**한다.
   공용 DNS나 라우터 주소를 보조 DNS로 남기면 일부 질의가 필터를 우회할 수 있다.
5. 저장 후 Wi-Fi를 껐다 켜고, 브라우저 보안 DNS도 아래처럼 끈다.
6. AdGuard 관리 화면의 **쿼리 로그**에서 스마트폰의 질의가 들어오는지 확인한다.

위 Wi-Fi 수동 DNS는 집 Wi-Fi에서만 적용된다. 셀룰러 및 다른 Wi-Fi에서는 위 Tailscale 절차로 사용한다.
이 설치는 IPv4 전용이다. PC/휴대폰이 공유기에서 별도 IPv6 DNS도 받으면 필터를 우회할 수 있으므로
실제 쿼리 로그와 클라이언트의 DNS 목록을 확인한다. IPv6 또는 앱 자체 DNS까지 강제 차단하는 설정은 이번 범위에 포함하지 않는다.

## 브라우저에서 DoH(보안 DNS) 끄기 — PC 및 스마트폰

- **Chrome**: 설정 → 개인정보 보호 및 보안 → 보안 → **보안 DNS 사용 끄기**.
  PC에서는 `chrome://settings/security`에서 찾을 수 있다.
- **Edge**: 설정에서 **보안 DNS**를 검색해 사용을 끈다.
- **Firefox**: 설정 → 개인정보 및 보안 → **DNS over HTTPS → 끄기**.
- 설정 후 브라우저를 완전히 종료했다가 다시 연다. 기존 광고/도메인 응답은 캐시에 남아 있을 수 있다.

## 설치·시작·상태·검증

구성과 데이터는 위 경로에 이미 설치되어 있다. 재생성할 때:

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

`verify.py`는 LAN/Tailscale 주소 바인딩, 고정 IP, UDP/TCP 응답, 광고 A/AAAA 차단, 인증, 쿼리 로그,
기존 서비스 상태를 확인하고 `evidence/verification.txt`에 실제 출력을 저장한다.
서버 자체에서 Tailscale 주소로 질의한 검증과 실제 휴대폰이 셀룰러로 연결한 검증은 구분해야 한다.
서버를 재부팅하지 않고 컨테이너 재시작 후에도 설정과 필터 유지 여부를 검증했다.
명시적으로 `docker compose stop/down`한 뒤에는 `docker compose up -d`로 다시 시작해야 한다.

## 업그레이드

공식 안정 릴리스와 Docker 설치 설명을 먼저 확인한다. 현재 Compose는 digest까지 고정되어 있어 `pull`만으로 버전이 바뀌지 않는다.

1. 이 디렉터리에서 `umask 077`을 실행한다.
2. `docker compose stop adguardhome` 후 `tar -czf backup-before-upgrade.tar.gz compose.yaml conf work`로 백업한다.
   다음 업그레이드 때는 이전 백업을 덮어쓰지 않도록 날짜를 파일 이름에 붙인다.
3. 원하는 공식 안정 버전 이미지를 `docker pull adguard/adguardhome:버전`으로 받는다.
   `docker image inspect adguard/adguardhome:버전 --format '{{index .RepoDigests 0}}'`으로 digest를 확인한다.
4. `compose.yaml`의 `image:`를 해당 버전과 digest로 바꾼다. LAN 바인딩과 기존 네트워크 설정은 유지한다.
5. 위 설정 검사 명령을 실행한 뒤 `docker compose up -d`와 `python3 verify.py`로 검증한다.
6. 실패하면 AdGuard를 중지하고 백업한 Compose와 데이터를 복원한 뒤 `docker compose up -d`한다.

## 롤백

DNS 장애를 피하려면 두 클라이언트의 설정을 먼저 원래대로 되돌린다.
Tailscale 전역 DNS도 적용했다면 **전역 nameserver와 Override DNS를 원래대로 복원한 뒤** 서버를 중지한다.

- Windows: 원래 DNS가 자동이었다면 **DNS 서버 주소 자동 받기**, 수동이었다면 기록해 둔 주소를 복원한다.
  `ipconfig /flushdns` 후 브라우저를 다시 연다.
- Android: 원래 DHCP였다면 해당 집 Wi-Fi의 **IP 설정 → DHCP**로 복원한다.
  원래 고정이었다면 기록한 IP/DNS 설정을 복원한다. Private DNS와 브라우저 DoH도 기록한 원래 값으로 되돌린다.

서버에서 컨테이너를 중지·제거한다:

```bash
cd /home/eruin/project/adguard-home
docker compose down
```

`conf/`, `work/`와 문서는 남는다. 기존 서버 DNS와 다른 서비스는 변경하지 않았으므로 서버 네트워크 복원 작업은 없다.
`allow-lan.sh`로 이번에 추가한 UFW 규칙도 제거하려면 서버 터미널에서 다음을 실행한다.

```bash
sudo ufw delete allow in on enp2s0 from 192.168.0.0/24 to 192.168.0.3 port 53 proto udp
sudo ufw delete allow in on enp2s0 from 192.168.0.0/24 to 192.168.0.3 port 53 proto tcp
sudo ufw delete allow in on enp2s0 from 192.168.0.0/24 to 192.168.0.3 port 3000 proto tcp
```

## 공식 참고 자료

- [AdGuard Docker 설치](https://adguard-dns.io/kb/adguard-home/docker/)
- [AdGuard 설정 항목](https://github.com/AdguardTeam/AdGuardHome/wiki/Configuration)
- [v0.107.79 릴리스](https://github.com/AdguardTeam/AdGuardHome/releases/tag/v0.107.79)
- [Chrome 보안 DNS 설정](https://support.google.com/chrome/answer/10468685)
- [Firefox DoH 설정](https://support.mozilla.org/en-US/kb/dns-over-https)
- [Tailscale DNS 설정](https://tailscale.com/docs/reference/dns-in-tailscale)
- [Tailscale 클라이언트 DNS 사용 설정](https://tailscale.com/docs/features/client/manage-preferences)
