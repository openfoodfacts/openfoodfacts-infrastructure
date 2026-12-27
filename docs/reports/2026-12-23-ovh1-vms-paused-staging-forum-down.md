# 2026-12-23 OVH1 VMs paused: staging, forum, Folksonomy and Mirabelle down

## Symptoms

On 2026-12-23, https://status.openfoodfacts.org/ showed many services down,
all opened within a few minutes (16:18–16:22 UTC):

* Staging deployment (`world.openfoodfacts.net`) and other staging services on `.net`:
  Nutri-Patrol, Search, Taxonomy editor, Open Prices API, facets knowledge panels
* Forum (`forum.openfoodfacts.org`)
* Folksonomy Engine (`api.folksonomy.openfoodfacts.org`)

Mirabelle (`mirabelle.openfoodfacts.org`) had been reported down since 13:09.

From outside, all of them answered `502 Bad Gateway` (Folksonomy `500`)
through the OVH reverse proxy (`proxy1.openfoodfacts.org`, container 101 on ovh1),
while production (`world.openfoodfacts.org`, on Scaleway) was fine.

## Investigation

### Backends

From the reverse proxy configs (`confs/ovh1-reverse-proxy/nginx/sites-enabled/`), the failing sites go to:

* `10.1.0.200`: VM 200 `dockers-staging` (staging .net services)
* `10.1.0.202`: VM 202 `discourse` (forum)
* `10.1.0.108`: CT 108 `folksonomy`
* `10.1.0.106`: CT 106 `mirabelle`

From container 101, `10.1.0.200` and `10.1.0.202` did not answer ping, 108 and 106 did.

All four are on ovh1. Proxmox showed both VMs in the `io-error` state:

```
root@ovh1:~# pvesh get /cluster/resources --type vm | grep -E 'qemu/200|qemu/202'
│ qemu/200 │ qemu │ ... │ dockers-staging │ ovh1 │ ... │ io-error │ ...
│ qemu/202 │ qemu │ ... │ discourse       │ ovh1 │ ... │ io-error │ ...
```

`io-error` means QEMU paused the VM because a write to one of its block devices failed.

### Disk space on ovh1

When we looked (around 17:20), the ovh1 pool was not full:

```
NAME    SIZE  ALLOC   FREE  CKPOINT  EXPANDSZ   FRAG    CAP  DEDUP    HEALTH  ALTROOT
rpool   920G   687G   233G        -         -    71%    74%  1.00x    ONLINE  -
```

But the containers 106 and 108 logged `No space left on device` at the same moments
(16:29, 16:50), although each had plenty of room left in its own quota (108: 29G free).
So the whole `rpool` was most likely full for a while in the afternoon, and space came back
before we looked:

* in CT 108, PostgreSQL log stops at 16:03 and `postgresql@15-main` failed at 16:08 (crash, not shut down properly)
* in CT 106, datasette fails with `unable to open database file` from 16:08 (SQLite cannot create its temp files)
* VM 200 / 202 writes failing with ENOSPC is what puts a VM in `io-error`

We did not confirm what filled the pool and what freed it. Facts that point in that direction:

* `rpool/vm-200-disk-0` (staging) had written ~80G since midnight (size of its daily snapshot)
* sanoid pruning on ovh1 had been deferred all day:
  `deferring pruning of rpool/vm-200-disk-0@autosnap_2026-12-23_07:00:06_hourly - rpool/vm-200-disk-0 is currently in zfs send or receive`,
  because a syncoid replication to ovh3 (snapshot `syncoid_ovh3_2026-12-23:13:07:40`) was stuck, see below.

TODO: check `zpool history -il rpool` on ovh1 for 2026-12-23 12:00–17:30 and the Proxmox storage graph
to confirm when the pool filled up and what freed it.

### ovh3 (backups) is degraded and nearly full

ovh3 is the replication target (syncoid) and serves the `backups` NFS storage to the cluster.

```
root@ovh3:~# zpool status -x; zpool list
  pool: rpool
 state: DEGRADED
status: One or more devices is currently being resilvered.
  scan: resilver in progress since Wed Dec 16 19:06:47 2026
	8.23T resilvered, 81.97% done, 1 days 12:35:15 to go
	    replacing-5            DEGRADED     0     0     0
	      3351033270367322736  UNAVAIL      0     0     0  was /dev/sdf1/old
	      sdf                  ONLINE       0     0     0  (resilvering)
NAME    SIZE  ALLOC   FREE  CKPOINT  EXPANDSZ   FRAG    CAP  DEDUP    HEALTH  ALTROOT
rpool  65.5T  62.0T  3.46T        -         -    72%    94%  1.00x  DEGRADED  -
```

Load average was ~19. A resilver on a 94% full, 72% fragmented pool makes all I/O very slow:
the syncoid receive from ovh1 was stuck, and NFS stopped answering in time.

On ovh1, the `backups` storage was unreachable:

```
root@ovh1:~# pvesm status
got timeout
unable to activate storage 'backups' - directory '/mnt/pve/backups' does not exist or is unreachable
```

### ISOs attached to the VMs

Both VMs still had an install ISO from the `backups` NFS storage in their virtual CD drive:

```
VM 200: ide0: backups:iso/debian-11.0.0-amd64-netinst.iso,media=cdrom,size=377M
VM 202: ide2: backups:iso/ubuntu-20.04.3-live-server-amd64.iso,media=cdrom
```

The NFS mount is a `hard` mount (Proxmox default), so any access blocks until the server answers.
This made recovery harder: `qm set ... --ide0 none` failed with
`qmp command 'eject' failed - got timeout`, because QEMU was blocked on the NFS mount.

### Mirabelle: scraper

Independently, Mirabelle was overloaded by a scraper rotating over many IPs, all sending the same kind of expensive query:

```
GET /products/all?_facet_size=max&brands__like=The+Baker%25&countries_en__exact=India&...
```

Each request computes facets over the whole products table.
The single datasette process could not keep up (upstream timeouts on the proxy since at least 15:29),
which explains Mirabelle being reported down from 13:09.

On the reverse proxy (101), nginx workers also ran out of file descriptors:

```
2026/12/23 17:08:47 [alert] 30403#30403: *96231079 socket() failed (24: Too many open files) while connecting to upstream, client: ..., server: mirabelle.openfoodfacts.org
```

Workers had the default 1024 open files limit with ~650 already in use each.
Those workers serve every site behind the OVH proxy, so this can affect more than Mirabelle.

### Side finding: NFS on ovh3 is reachable from the internet

`dmesg` on ovh3 is full of `RPC: fragment too large: 1195725856` (and similar).
`1195725856` is `"GET "` in ASCII and `369295617`/`…21` are TLS handshake starts:
internet scanners are hitting the NFS port with HTTP/TLS.
Exports are limited to internal addresses, so no data is exposed, but nfsd should not be reachable from outside.

## Resolution

On ovh1:

1. Stop Proxmox from remounting the NFS storage, and detach the hung mount
   (`umount -f` said "device is busy", the lazy unmount worked):

   ```bash
   pvesm set backups --disable 1
   umount -f -l /mnt/pve/backups
   ```

2. Resume the VMs (both then reported `running`), and eject the ISOs so they no longer depend on NFS:

   ```bash
   qm resume 200; qm resume 202
   qm set 200 --ide0 none,media=cdrom && qm set 202 --ide2 none,media=cdrom
   ```

   Staging and the forum came back.

3. Folksonomy (CT 108): start PostgreSQL (crash recovery went fine), then restart the API:

   ```bash
   pct exec 108 -- systemctl start postgresql@15-main
   pct exec 108 -- systemctl restart folksonomy
   ```

4. Mirabelle (CT 106): datasette hung on restart (`Waiting for connections to close`),
   so it was killed (systemd restarts it):

   ```bash
   pct exec 106 -- systemctl kill -s KILL datasette
   ```

5. Reverse proxy (CT 101):
   * raised nginx limits by hand in `/etc/nginx/nginx.conf`:
     `worker_rlimit_nofile 65535;` (top level) and `worker_connections 8192;` (in `events`)
   * blocked the scraper on Mirabelle: requests with `_facet_size=max` now get a 403
     ([PR #778](https://github.com/openfoodfacts/openfoodfacts-infrastructure/pull/778)),
     deployed with `git pull` in `/opt/openfoodfacts-infrastructure` and an nginx reload.
   * datasette had to be killed once more after the deploy to drop the queries already in progress.

All services were answering again by the end of the afternoon.

## Lessons learned

* Do not leave ISOs from NFS storage attached to VMs: it makes a VM depend on ovh3 for no benefit,
  and with a `hard` NFS mount the VM cannot even be managed (eject, resume…) while NFS hangs.
* A slow replication target is not harmless: a stuck syncoid send to ovh3 blocks sanoid pruning on the source,
  so snapshots pile up on ovh1, during a day where staging writes a lot.
* ovh3 at 94% full turns a disk replacement into an outage.
* The reverse proxy nginx needs a file descriptor limit well above the default 1024.
* There was no alert on ovh1 pool usage or on VMs in `io-error`; we learned about it from the status page.

## Follow-ups

* **DONE** remove ISOs from VMs 200 and 202.
* **TODO** check other VMs for attached ISOs: `grep -l 'backups:iso' /etc/pve/qemu-server/*.conf` on each node.
* **TODO** re-enable the `backups` storage on ovh1 once the ovh3 resilver is done: `pvesm set backups --disable 0`.
* **TODO** confirm what filled the ovh1 pool (`zpool history`, storage graph), see above.
* **TODO** check the syncoid ovh1 → ovh3 job is not stuck any more, and that sanoid pruning catches up on ovh1.
* **DOING** free space on ovh3 (94% full): obsolete replicas (off1/off2 `attic`, decommissioned VMs), stale snapshots, old vzdump files.
* **TODO** firewall NFS (2049, rpcbind) on ovh3 to the internal network only.
* **TODO** put `/etc/nginx/nginx.conf` of the OVH reverse proxy (101) under version control in `confs/ovh1-reverse-proxy/nginx/`, with the new limits.
* **TODO** Mirabelle: if the scraper changes its pattern, put it behind Anubis, and consider lowering `sql_time_limit_ms` (280 s) in `d-serve.sh`.
* **TODO** alerting on ZFS pool usage (ovh1, ovh3) and on Proxmox VMs not in `running` state.
