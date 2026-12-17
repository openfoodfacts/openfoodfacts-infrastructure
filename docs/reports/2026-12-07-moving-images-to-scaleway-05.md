# Moving images to scaleway-05

We [temporarily moved images to scaleway-03](./2026-09-23-temporarily-moving-images-to-scaleway-03.md)
but now we want to put them in their target server: scaleway-05.
(so that open prices, hosted on scaleway-03 does not have problems when images are on heavy duty).

## Syncing images to scaleway-05

I added an operator for `scaleway-05` on `scaleway-01`,
by editing `ansible/host_vars/scaleway-05/sanoid.yml`
and running `ansible-playbook sites/proxmox-node.yml -l scaleway-05 --tags sanoid`

Then manually run:
```
time syncoid --no-sync-snap --no-privilege-elevation scaleway05operator@scaleway-01.infra.openfoodfacts.org:zfs-hdd/podata zfs-hdd/off-backups/scaleway-01-podata-hdd
time syncoid --no-sync-snap --no-privilege-elevation scaleway05operator@scaleway-01.infra.openfoodfacts.org:zfs-hdd/podata/images zfs-hdd/off-backups/scaleway-01-podata-hdd/images
```

it took 5 days…

I then edited `/etc/sanoid/syncoid-args.conf` to add the same targets.

## Creating the CT

I created a container for the images reverse-proxy,
following [Proxmox / how to create a new container with ansible](../explanation/proxmox.md#how-to-create-a-new-container-with-ansible)


### mounting images

We need to mount images in the container,

I logged inside the CT to `mkdir -p /mnt/off/images`

Note that I must have a folder named `images`
because the url of images starts with `images/products/...`

and I did edit `/etc/pve/lxc/117.conf` on `scaleway-05` to add the:
```ini
mp0: /zfs-hdd/off-backups/scaleway-01-podata-hdd/images,mp=/mnt/off/images
```
then on the host: `pct stop 117 && pct start 117`


## Reverse proxy install

### Moving certificates

I followed [How to copy nginx certificates](../how-to/how-to-copy-nginx-certs.md)
to copy certificates from `scaleway-images-tmp` to the new container.

### Configurations

I created `confs/scaleway-images`  and added needed `nginx` and `fail2ban` file and folders. (copied from `confs/scaleway-images-tmp`)

I added a public ipv6 to the container, for ipv4 we will need NATing through the revers proxy.

Consequently, in the CT variables, I also put `iptables_public_ports: [22, 80, 443]`

### Running ansible for reverse proxy


After some modifications of ansible to verify fail2ban rules, I did run:

```
ansible-playbook sites/reverse-proxy.yml -l scaleway-images-tmp
```
