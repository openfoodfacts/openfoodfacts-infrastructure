# WireGuard

We use [WireGuard](https://www.wireguard.com/) to build an encrypted, peer-to-peer
overlay network between our servers and to provide VPN access for administrators.

This replaces (in the long term) the point-to-point [Stunnel](./stunnel.md)
connections between data centers. The Stunnel migration is a separate follow-up
project; Stunnel stays untouched while WireGuard is rolled out.

## Goals

- Encrypted peer-to-peer communication between all servers of the different
  data centers (no single gateway per data center).
- Transparent reachability of our internal `10.x` addresses, so that existing
  tools (SSH, Ansible, Proxmox, databases) can keep using internal addresses.
- Two admin ingress nodes in different data centers so that admins can still
  reach the remaining servers if one data center is down.
- No public exposure of admin interfaces beyond the WireGuard endpoint itself.

## Network plan

### Sites and internal subnets

We only run WireGuard on "real" hosts (Proxmox nodes and standalone servers),
not in LXC containers or Proxmox VMs. Containers and VMs reach other sites
through the routing of their host.

The old Free data center no longer exists: `off1` and `off2` were migrated to
`scaleway-04` and `scaleway-05` (see
[the migration report](../../reports/2026-10-10-migrating-off1-off2-to-scaleway-04-05.md)).
The inventory still contains the old `proxy_off1` / `proxy_off2` entries; their
status is to be clarified.

| Site | Hosts | Internal subnets | Site gateway announcing the subnets |
| ---- | ----- | ------------------ | ------------------------------------ |
| Scaleway | scaleway-01 … scaleway-05 | `10.13.0.0/16` (hosts `10.13.0.1`–`.5`, guests `10.13.1.x/16`) | `scaleway-01` (`10.13.0.1`) |
| OVH | ovh1, ovh2, ovh3 | `10.0.0.0/24` (hosts `.1`–`.3`), `10.1.0.0/24` (guests) | `ovh1` (`10.0.0.1`) |
| Hetzner | hetzner-01, hetzner-02 | `10.12.0.0/24` (hosts `.1`/`.2`), `10.12.1.0/24` (guests) | `hetzner-02` (`10.12.0.2`) |
| Moji | osm45 | `10.3.0.0/24` (guests) | `osm45` |
| GCP | monitoring-01, gpu-01 | no private subnet documented | overlay IP only |
| Kimsufi | ks1 | no private subnet documented | overlay IP only |

The exact subnets still have to be confirmed during PR review.

Within a site, the hosts already communicate over a fast local network:

- OVH: `10.0.0.0/8` on `vmbr0` (bridged to a physical NIC, MTU 9000), gateway
  `10.0.0.1`/`.2`/`.3`, guests in `10.1.0.0/24`.
- Scaleway: Proxmox cluster network `10.13.0.0/16`.
- Hetzner: vSwitch `10.12.0.0/24`.
- Moji: `10.3.0.0/24`.

Therefore **intra-site traffic never goes through WireGuard**. On each host the
site's own subnets are listed in `wireguard__local_subnets` and are filtered out
from all peers' `AllowedIPs`, so the local connected routes keep winning. This is
important because specific routes (e.g. `10.1.0.0/24`) are more specific than the
local `10.0.0.0/8` connected route and would otherwise pull local traffic into the
tunnel (and reduce MTU from 9000 to ~1420).

### Overlay addressing

- Mesh hosts: `100.64.0.0/24` (one `/32` per host)
- Admin pool ingress `ovh1`: `100.64.254.0/24` (ingress address `.1`)
- Admin pool ingress `scaleway-01`: `100.64.255.0/24` (ingress address `.1`)

IPv4 is enough for the overlay. Endpoints may use IPv6 (e.g. Moji).

### Mesh vs. gateway role

Every real host is a WireGuard peer (full mesh), which avoids an extra hop and
a bandwidth bottleneck for the large ZFS/syncoid transfers between data centers.
For the shared guest subnets, only **one host per site** announces the subnet
(`wireguard__advertised_subnets`), to avoid duplicate `AllowedIPs` for the same
subnet. The other hosts only announce their unique overlay `/32`.

### Ingress nodes

The two admin ingress interfaces run directly on:

- `ovh1` (OVH)
- `scaleway-01` (Scaleway)

Each ingress host has a second interface `wg-admin`:

- `ovh1`: address `100.64.254.1/32`, listen port `51821`
- `scaleway-01`: address `100.64.255.1/32`, listen port `51821`

Admin clients connect to one ingress at a time (manual failover). Their traffic
keeps its real source IP (no NAT/masquerade): every mesh host routes both admin
pools to the corresponding ingress peer, and the ingress node forwards to the
admin peer. This requires IPv4 forwarding on the ingress hosts.

Admin clients use split tunneling: only internal subnets and the overlay network
are routed through the tunnel, regular Internet traffic uses the local connection.

Example client config (private key generated locally, never stored on a server):

```ini
[Interface]
PrivateKey = <client private key>
Address = 100.64.254.10/32
MTU = 1420

[Peer]
PublicKey = <public key of ovh1 wg-admin interface, see `wg show wg-admin public-key`>
AllowedIPs = 10.0.0.0/24, 10.1.0.0/24, 10.3.0.0/24, 10.12.0.0/16, 10.13.0.0/16, 100.64.0.0/16
Endpoint = 146.59.148.140:51821
PersistentKeepalive = 25
```

For the second ingress (`scaleway-01`), use `Address = 100.64.255.10/32` and
`Endpoint = 151.115.132.11:51821`.

Admin clients are registered in `ansible/group_vars/all/wireguard.yml`:

```yaml
wireguard__admin_clients:
  ovh1:
    - name: alice-laptop
      public_key: <client public key>
      address_v4: 100.64.254.10
  scaleway-01:
    - name: alice-laptop
      public_key: <client public key>
      address_v4: 100.64.255.10
```

## Security model

- Mesh traffic (`100.64.0.0/24`) is treated as trusted like internal hosts.
- Admin networks (`100.64.254.0/24`, `100.64.255.0/24`) are **not** added to
  `off_private_networks_v4` and **not** ignored by fail2ban. They only get
  explicit port access through the iptables role (`iptables_vpn_admin_allowed_ports`,
  currently `22`, `443`, `8006`).
- The existing `PrivateNet4` (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`)
  still allows all private sources to all ports on the hosts where it is used.
  Admin pools are deliberately kept out of this set.
- SSH stays publicly reachable as a break-glass access if WireGuard fails.
- Server private keys are generated on the hosts and never committed to git.
  Admin public keys are stored in `ansible/group_vars/all/wireguard.yml`.
- Revocation: remove the public key from `wireguard__admin_clients` and re-run
  `sites/vpn.yml` on the ingress hosts.

## Ansible configuration

- Role: `ansible/roles/wireguard/`
- Playbook: `ansible/sites/vpn.yml` (`hosts: wireguard_mesh`)
- Global vars: `ansible/group_vars/all/wireguard.yml`
- Per-host vars: `ansible/host_vars/<host>/wireguard.yml`
- Inventory groups: `wireguard_mesh` (all real hosts, see
  `ansible/inventory.production.ini`), `wireguard_ingress` (`ovh1`,
  `scaleway-01`)

The playbook targets `wireguard_mesh` explicitly, so hosts in
`non_ansible_hosts` (OVH, ks1, osm45, …) can participate without being added to
the regular Ansible base configuration. Only hosts with
`wireguard__enabled: true` are configured; all other host definitions are
prepared but disabled.

Pilot: `ovh1` and `ovh2` are enabled. `scaleway-01` is prepared as the second
ingress node and only needs `wireguard__enabled: true` to be activated.

### Raw mode for legacy hosts (no recent Python needed)

`ansible-core 2.21` requires Python >= 3.9 on the target host. Several older
hosts (`ovh1`, `ovh2`, `ovh3`, `ks1`, `osm45`) do not have such a Python.
Therefore those hosts have `wireguard__raw_mode: true` in their
`host_vars/<host>/wireguard.yml`, and the role uses `ansible.builtin.raw`
(SSH + shell only) for them:

- no `gather_facts` in `sites/vpn.yml` (`gather_facts: false`),
  because the `setup` module needs Python;
- package installation, key generation, file writing (base64 over the
  connection), sysctl and systemd calls are done with `raw`;
- public keys are still collected from all active hosts in the same run and
  written into the other hosts' `[Peer]` sections, so raw and non-raw hosts can
  be mixed in one mesh.

Check mode is supported:

```bash
ansible-playbook sites/vpn.yml --check --diff -l ovh1
```

In check mode the role only runs read-only commands (package check, key
presence, current file content, sysctl, service state) and prints a unified diff
for changed files, with private key lines redacted. It does not install
packages, generate keys, or write files.

### Roles of hosts

| Host | `wireguard__enabled` | Overlay | Announces | Ingress |
| ---- | --------------------- | ------- | --------- | ------- |
| ovh1 | true | 100.64.0.1 | 10.0.0.0/24, 10.1.0.0/24 | 100.64.254.0/24 |
| ovh2 | true | 100.64.0.2 | – | – |
| ovh3 | false | 100.64.0.3 | – | – |
| scaleway-01 | false | 100.64.0.11 | 10.13.0.0/16 | 100.64.255.0/24 |
| scaleway-02 … 05 | false | 100.64.0.12 … .15 | – | – |
| hetzner-01 | false | 100.64.0.21 | – | – |
| hetzner-02 | false | 100.64.0.22 | 10.12.0.0/16 | – |
| osm45 | false | 100.64.0.31 | 10.3.0.0/24 | – |
| monitoring-01 | false | 100.64.0.41 | – | – |
| gpu-01 | false | 100.64.0.42 | – | – |
| ks1 | false | 100.64.0.51 | – | – |

The private key is generated on the host under `/etc/wireguard/<iface>.private.key`
and is read into the configuration template; it is never written to the repository.

The role writes:

- `/etc/wireguard/wg0.conf` (mesh)
- `/etc/wireguard/wg-admin.conf` (only on ingress nodes)
- `/etc/wireguard/wireguard-peers.json` (public key → name mapping for metrics)
- `/usr/local/lib/wireguard-exporter/wireguard_exporter.py`
- `/etc/systemd/system/wireguard-exporter.service`

Firewall rules added by `wg-quick` `PostUp`/`PostDown`:

- UDP `51820` (mesh)
- UDP `51821` (admin, ingress only)
- TCP `9586` from the mesh network (Prometheus exporter)

On hosts managed by the `iptables` role, the same rules and the VPN ipsets
(`VPNMesh4`, `VPNAdmin4`) are written to `/etc/iptables/rules.v4` via
`iptables_public_udp_ports`, `iptables_vpn_mesh_networks_v4`,
`iptables_vpn_admin_networks_v4` and `iptables_vpn_admin_allowed_ports`.

On hosts that are not managed by the `iptables` role (currently `ovh1` and
`ovh2`), the role still opens the WireGuard UDP ports and the exporter port via
`wg-quick` `PostUp`/`PostDown`. The admin ports (`22`, `443`, `8006`) must be
allowed by the existing host firewall there; `22` is already public.

### Prometheus metrics

The exporter exposes on port `9586`:

- `wireguard_wg_command_success`
- `wireguard_interface_up{interface}`
- `wireguard_peer_last_handshake_seconds{interface,peer,public_key}`
- `wireguard_peer_receive_bytes_total{interface,peer,public_key}`
- `wireguard_peer_transmit_bytes_total{interface,peer,public_key}`

The Prometheus scrape configuration itself lives in the monitoring repository.

## Checks

On a host:

```bash
sudo wg show
sudo systemctl status wg-quick@wg0
sudo systemctl status wg-quick@wg-admin   # ingress nodes only
sudo systemctl status wireguard-exporter
curl -s http://127.0.0.1:9586/metrics
sudo iptables -S INPUT | grep -E '51820|51821|9586'
sudo ip route | grep -E '10\.(0\.0|1\.0|3\.0|12\.|13\.)'
```

From another host:

```bash
ping 100.64.0.1
ssh 10.1.0.101
```

## Rollout plan

1. Pilot on `ovh1` and `ovh2` (both already share the OVH local network, so this
   validates the role, key exchange, service, firewall and metrics).
2. Enable `scaleway-01` to activate the second ingress and test cross-DC routing.
3. Enable the remaining hosts one by one (add `wireguard__enabled: true` in
   `host_vars/<host>/wireguard.yml` and run `sites/vpn.yml` over the full mesh).
4. Add admin public keys to `wireguard__admin_clients` and distribute generated
   client configs.
5. Later: replace Stunnel connections by WireGuard paths (follow-up project),
   the service hardening / removal of public admin endpoints is also a separate
   project.

## Open points

- Confirm the exact internal subnets and the site gateway of each site during PR
  review.
- Clarify whether `proxy_off1` / `proxy_off2` (old Free proxies) still exist.
- Verify `osm45` host IPv6 endpoint (`2a06:c484:5::45` in
  `docs/reference/moji-datacenter.md` vs `2a06:c484:5::102` in the inventory).
- MTU of cross-DC transfers has to be tested once hosts with public MTU 1400
  (e.g. scaleway-04/05) are involved. Currently Syncoid stays on SSH.
