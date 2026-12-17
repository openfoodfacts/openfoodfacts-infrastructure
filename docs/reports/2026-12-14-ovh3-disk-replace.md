# 2026-12-14 ovh3 disk replace

We had once again a failure on OVH3, resulting as the disk being put offline.

We got an email on 13/12 15:31:
```
The number of I/O errors associated with a ZFS device exceeded
acceptable levels. ZFS has marked the device as faulted.

 impact: Fault tolerance of the pool may be compromised.
    eid: 12736622
  class: statechange
  state: FAULTED
   host: ovh3
   time: 2026-12-13 14:31:23+0000
  vpath: /dev/sdf1
  vphys: pci-0000:00:1f.2-ata-6
  vguid: 0x2E8143013EC28270
  devid: ata-HGST_HUH721212ALE601_8DH3W72H-part1
   pool: 0x0600B76D0B2E72DB
```

On ovh3:
```bash
zpool status
    pool: rpool
  state: DEGRADED
  status: One or more devices are faulted in response to persistent errors.
    Sufficient replicas exist for the pool to continue functioning in a
    degraded state.
  action: Replace the faulted device, or use 'zpool clear' to mark the device
    repaired.
    scan: scrub in progress since Sun Dec 13 00:24:02 2026
    8.53T scanned at 67.0M/s, 8.29T issued at 65.1M/s, 61.8T total
    48K repaired, 13.40% done, 9 days 23:35:22 to go
  config:

    NAME        STATE     READ WRITE CKSUM
    rpool       DEGRADED     0     0     0
      raidz2-0  DEGRADED     0     0     0
        sda     ONLINE       0     0     0
        sdb     ONLINE       0     0     0
        sdc     ONLINE       0     0     0
        sdd     ONLINE       0     0     0
        sde     ONLINE       0     0     0
        sdf     FAULTED     13     0     0  too many errors  (repairing)

smartctl -i /dev/sdf |grep -i "serial num"
  Serial Number:    8DH3W72H
```


As always, I asked for a replacement to OVH3 support, on our mecenat account.
on 14.12.2026 14:44

Here is the content of the ticket.

```
CS17379269

Numéro de série du ou des disques défectueux :
8DH3W72H

Si le ou les disques à remplacer ne sont pas détectés, renseignez ici les numéros de série des disques à conserver :
5PHH715D
8DKZYH9H
8DJ8YH1H
5PHAYLUF
8CKERNSE

Pour les serveurs de type HG ou FS uniquement, si l’identification LED n’est pas disponible, merci de nous confirmer le changement de pièce en arrêtant votre serveur (coldswap) :
Yes

Possédez-vous une sauvegarde de vos données ?
Yes

Quel est l'état de vos volumes RAID ?
We don't have material RAID

zpool status
    pool: rpool
  state: DEGRADED
  status: One or more devices are faulted in response to persistent errors.
    Sufficient replicas exist for the pool to continue functioning in a
    degraded state.
  action: Replace the faulted device, or use 'zpool clear' to mark the device
    repaired.
    scan: scrub in progress since Sun Dec 13 00:24:02 2026
    8.53T scanned at 67.0M/s, 8.29T issued at 65.1M/s, 61.8T total
    48K repaired, 13.40% done, 9 days 23:35:22 to go
  config:

    NAME        STATE     READ WRITE CKSUM
    rpool       DEGRADED     0     0     0
      raidz2-0  DEGRADED     0     0     0
        sda     ONLINE       0     0     0
        sdb     ONLINE       0     0     0
        sdc     ONLINE       0     0     0
        sdd     ONLINE       0     0     0
        sde     ONLINE       0     0     0
        sdf     FAULTED     13     0     0  too many errors  (repairing)

Informations complémentaires :
We want to replace the device asap.

Quel est le résultat des tests smartctl ?
smartctl -l error /dev/sdf
smartctl 7.2 2020-12-30 r5155 [x86_64-linux-5.4.203-1-pve] (local build)
Copyright (C) 2002-20, Bruce Allen, Christian Franke, www.smartmontools.org

=== START OF READ SMART DATA SECTION ===
SMART Error Log Version: 1
ATA Error Count: 1
	CR = Command Register [HEX]
	FR = Features Register [HEX]
	SC = Sector Count Register [HEX]
	SN = Sector Number Register [HEX]
	CL = Cylinder Low Register [HEX]
	CH = Cylinder High Register [HEX]
	DH = Device/Head Register [HEX]
	DC = Device Command Register [HEX]
	ER = Error register [HEX]
	ST = Status register [HEX]
Powered_Up_Time is measured from power on, and printed as
DDd+hh:mm:SS.sss where DD=days, hh=hours, mm=minutes,
SS=sec, and sss=millisec. It "wraps" after 49.710 days.

Error 1 occurred at disk power-on lifetime: 26893 hours (1120 days + 13 hours)
  When the command that caused the error occurred, the device was active or idle.

  After command completion occurred, registers were:
  ER ST SC SN CL CH DH
  -- -- -- -- -- -- --
  40 43 00 00 00 00 00  Error: UNC at LBA = 0x00000000 = 0

  Commands leading to the command that caused the error were:
  CR FR SC SN CL CH DH DC   Powered_Up_Time  Command/Feature_Name
  -- -- -- -- -- -- -- --  ----------------  --------------------
  60 78 68 08 49 93 40 08  40d+22:19:26.000  READ FPDMA QUEUED
  60 18 f8 e8 5f 93 40 08  40d+22:19:23.253  READ FPDMA QUEUED
  60 08 b0 68 4d 93 40 08  40d+22:19:23.252  READ FPDMA QUEUED
  60 d8 80 e0 47 93 40 08  40d+22:19:23.250  READ FPDMA QUEUED
  60 50 60 00 47 93 40 08  40d+22:19:23.249  READ FPDMA QUEUED
```


The ticket is imediately closed, but an intervention ticket CS17379270
is created, that program the intervention for the same day 14:50.

The intervention really happens only the day after at 12:09…

**FIXME**

So the morning after I did replace the disk and give resilvering a high priority:

```
zpool replace rpool /dev/sdf
echo 15000 > /sys/module/zfs/parameters/zfs_resilver_min_time_ms
```

As of Wednesday 16/12 at 20:07, the `zpool status` report was:

```
  scan: resilver in progress since Wed Dec 16 19:06:47 2026
	85.4G scanned at 1.47G/s, 1.58G issued at 27.8M/s, 61.2T total
	0B resilvered, 0.00% done, 26 days 16:11:57 to go
```
