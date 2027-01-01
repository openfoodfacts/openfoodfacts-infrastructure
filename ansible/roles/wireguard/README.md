# WireGuard role

This role sets up a WireGuard mesh between "real" hosts (Proxmox nodes and
standalone servers) and optional admin ingress interfaces on dedicated ingress
hosts.

The complete network plan, security model and rollout notes are in the
[WireGuard documentation](https://openfoodfacts.github.io/openfoodfacts-infrastructure/explanation/software/wireguard/).

## What it does

- Installs `wireguard-tools`.
- Generates a private key on each host (never stored in git) and reads its
  public key for the other peers.
- Writes `/etc/wireguard/<wireguard__interface>.conf` with all enabled mesh
  peers from the `wireguard_mesh` inventory group.
- On ingress hosts (hosts with `wireguard__admin_pool_v4`), also writes
  `/etc/wireguard/<wireguard__admin_interface>.conf` for admin clients.
- Enables IPv4 forwarding.
- Installs a small stdlib-only Prometheus exporter
  (`wireguard_exporter.py`) exposing handshake and transfer metrics.

## Variables

- `wireguard__enabled` (default `false`): only enabled hosts are configured.
- `wireguard__raw_mode` (default `false`): use `ansible.builtin.raw` instead of
  regular modules, for legacy hosts with Python < 3.9. Supports `--check`
  through read-only remote checks and unified diffs (private keys redacted).
- `wireguard__address_v4`: overlay address in `100.64.0.0/24`.
- `wireguard__local_subnets`: subnets directly reachable on the local network.
  They are never routed through WireGuard and are filtered out from peers'
  `AllowedIPs`.
- `wireguard__advertised_subnets`: subnets announced to the rest of the mesh.
  Usually only the site gateway host announces the site's guest subnet.
- `wireguard__endpoint_host`: optional override for the public endpoint, defaults
  to `ansible_ssh_host`.
- `wireguard__admin_pool_v4`, `wireguard__admin_address_v4`: set on ingress
  hosts to enable the admin interface.
- `wireguard__admin_clients`: mapping of ingress host name to a list of
  `{name, public_key, address_v4}` entries.
- `wireguard__prometheus_exporter_enabled`: installs/starts the exporter.

## Usage

```yaml
- name: WireGuard VPN mesh
  hosts: wireguard_mesh
  become: true
  roles:
    - role: wireguard
```

The role works on hosts that are excluded from the regular Ansible base
configuration (`non_ansible_hosts`), as long as SSH and sudo are available.
Python is only needed on hosts without `wireguard__raw_mode: true`.

To preview changes:

```bash
ansible-playbook sites/vpn.yml --check --diff -l ovh1
```

## Firewall

The role adds minimal runtime `iptables` rules via `wg-quick` `PostUp`/`PostDown`
(UDP listen port, admin listen port, exporter port from the mesh network). On
hosts managed by the `iptables` role, the generated persistent ruleset is
extended through the `iptables_vpn_*` variables in
`ansible/group_vars/all/wireguard.yml`.
