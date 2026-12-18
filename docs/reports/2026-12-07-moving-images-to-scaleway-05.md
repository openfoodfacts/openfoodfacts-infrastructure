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

I added a public ipv6 to the container, for ipv4 we will need NATing through the host.

As we will have a nginx server, in the CT variables,
I put `iptables_public_ports: [22, 80, 443]`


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


## Setting up the NAT

To setup the NAT, I just added the corresponding values for
`iptables__enable_ip_forward_v4` and `iptables_extra_rules_nat_v4`
in `ansible/host_vars/scaleway-05/iptables.yml`
(really adapting what was done for `scaleway-03`)

And then
```bash
ansible-playbook jobs/configure.yml -l scaleway-05 --tags iptables
```

## Reverse proxy install

### Moving certificates

I followed [How to copy nginx certificates](../how-to/how-to-copy-nginx-certs.md)
to copy certificates from `scaleway-images-tmp` to the new container.

### Configurations

I created `confs/scaleway-images`  and added needed `nginx` and `fail2ban` file and folders. (copied from `confs/scaleway-images-tmp`)

I then `git commit` & `push` on my branch,
before running ansible.

### Running ansible for reverse proxy

I first had to log on the CT and run a `mv /etc/nginx/nginx.conf{,.distrib}`
because the ansible job will replace this file.

I did run:

```
ansible-playbook sites/reverse-proxy.yml -l scaleway-images
```

## Testing


### Testing it

```bash
curl --connect-to images.openfoodfacts.org:443:151.115.132.15:443 \
  https://images.openfoodfacts.org/images/products/628/703/571/3790/1.400.jpg \
  -o /tmp/1.400.jpg
# and maybe, on linux:
xdg-open /tmp/1.400.jpg
```

```bash
curl --connect-to images.openfoodfacts.org:[2001:bc8:c025:11:117::]:443 \
  https://images.openfoodfacts.org/images/products/628/703/571/3790/1.400.jpg \
  -o /tmp/1.400.jpg
# and maybe, on linux:
xdg-open /tmp/1.400.jpg
```


## Adding ip to product opener configuration

I had to update the rule that redirect images url to images server,
so that it does an exception for our new server
(otherwise we can't fetch new images from the source server).

see https://github.com/openfoodfacts/openfoodfacts-server/pull/15918


## Changing DNS

Finally I changed the DNS zone using OVH console,
to have `images.openfoodfacts.org` be a `CNAME` to `scaleway-05.infra.openfoodfacts.org`

I can monitor by looking at `/var/log/nginx/images-access.log`
(seeing it augment on `scaleway-images`, and gradually stops on `scaleway-images-tmp`)

(I had to `chown nginx:adm images-*.log` BTW)

## Reporting fail2ban manual-ban

* On `scaleway-images-tmp`,
I did `sudo fail2ban-client status nginx-manual-ban` and copied "anned IP list"
* on `scaleway-images` I did:
  ```bash
  for ip in <pasted ips>;do fail2ban-client set nginx-manual-ban banip $ip;done
  ```