# Open Prices API slow / partly down: scraper on /api/v1/products

**Date**: 2026-12-15 (recurrences on 2026-12-17, 2026-12-18 and 2026-12-21)

**Authors**: @raphodn

**Status**: Mitigated

**Summary**: the Open Prices API (prices.openfoodfacts.org) was very slow and
partly down for several hours. A single client, disguised as a browser
(generic Mac Chrome User-Agent), was sending ~3.5 product searches per second,
each one a full scan of the products table.

**Impact**: ~40% of the API requests ended in 499 / 504 over 2 hours, for the
web app, the Smoothie app and the API integrations. The gunicorn workers were
saturated and killed by their 30 s timeout (`WORKER TIMEOUT`).

**Root Causes**:

* no rate limit at all on Open Prices, neither on scaleway-proxy (plain
  `proxy_pass`) nor in the backend
* the searches were expensive: `product_name__like` / `brands__like` become
  `ILIKE '%…%'` on ~5M products, run twice (results + pagination count),
  and `price_count` wasn't indexed

## Investigation

Open Prices runs on `scaleway-docker-prod-2` (docker compose, in
`~/open-prices-org`). The app nginx logs the client IP in `X-Forwarded-For`,
so requests per client are:

```bash
# the last X-Forwarded-For entry is the one added by scaleway-proxy
# (a client can send its own X-Forwarded-For, or rotate its User-Agent)
docker logs --since 2h open_prices-nginx-1 2>&1 | grep -v '\[error\]' | awk -F'"' '{n = split($8, ips, ", "); print ips[n]}' | sort | uniq -c | sort -rn | head -20
```

One IP made 25,169 of the requests in 2 hours, ~100 times more than the next
client. Nearly all of them were `GET /api/v1/products` with `size`,
`price_count__gte=1` and `product_name__like` and/or `brands__like`, without
paging: it was looking up products by name or brand, one after another.
The Open Prices frontend never sends these parameters together.

Sentry (Performance) showed `/api/v1/products` as the slowest endpoint by far,
at 10.6 s on average.

More commands in the
[Open Prices troubleshooting wiki page](https://github.com/openfoodfacts/open-prices/wiki/Troubleshooting-production).

## Resolution

* temporary block of the IP in the app nginx (lost on the next deploy)
* backend throttling for anonymous requests, 15 requests / min per IP and per
  gunicorn worker: https://github.com/openfoodfacts/open-prices/pull/1746
* indexes on the filtered fields (incl. a partial index on `price_count`):
  https://github.com/openfoodfacts/open-prices/issues/949

## Recurrence: 2026-12-17

The same scraper came back from a neighbouring IP, at ~5.6 requests per
second (~20,000 per hour). The backend throttling answered ~20,000 429s per
hour and the API stayed up, but each 429 still goes through gunicorn.

On 2026-12-18, a per-IP `limit_req` was added on scaleway-proxy in
`confs/scaleway-proxy/nginx/sites-enabled/prices.openfoodfacts.org`
(zone `prices`, 120 r/m, burst 120, like obf / opf / opff), in
`limit_req_dry_run` mode. It caught the scraper within seconds. To see who
would be limited:

```bash
grep 'dry run' /var/log/nginx/prices.errors.log | grep -o 'client: [^,]*' | sort | uniq -c | sort -rn | head -20
```

## Dry run results

From 2026-12-18 18:14 to 2026-12-19 18:12, 374,004 requests were over the
limit (the log may be rotated, hence `zgrep` and the `*`):

```bash
zgrep -h 'dry run' /var/log/nginx/prices.errors.log* | grep -o 'client: [^,]*' | sort | uniq -c | sort -rn | head -20
```

* 92% came from the scraper, which kept sending ~6 requests per second
  around the clock
* 5% came from the next client, an identified integration
* every other client had a few hundred requests over the limit per day,
  from bursts (daily crons starting, syncs)

The limit caps the speed, not the volume: 2 requests per second is still
~172,800 requests per day per IP, more than any legitimate client needs.
A client that waits and retries after a 429 gets all its data, so no
whitelist was added. Some unrelated clients share an IP (Cloudflare Workers,
Supabase edge functions), and so share a counter: whitelisting these IPs
would also whitelist anyone else behind them.

To see the User-Agents behind an IP:

```bash
awk -F'"' '{split($1,a," "); print a[1] " | " $6}' /var/log/nginx/prices.log | grep '^<IP> ' | sort | uniq -c | sort -rn | head
```

## Enforced: 2026-12-19

`limit_req_dry_run` was removed, and `limit_req_status` changed from 444 to
429, so API clients get a proper "Too Many Requests". To check:

```bash
# on scaleway-proxy: rejected requests per IP
awk '$9 == 429' /var/log/nginx/prices.log | awk '{print $1}' | sort | uniq -c | sort -rn | head
# on scaleway-docker-prod-2: the backend throttling 429s should drop
docker logs --since 10m open_prices-nginx-1 2>&1 | grep -v '\[error\]' | awk '{print $9}' | sort | uniq -c | sort -rn | head
```

In the first ~12 hours, 447,963 requests were rejected, 96% of them from the
scraper. It ignores the 429s and kept going at up to ~12 requests per second,
so the limit alone doesn't make it stop: its allowed share (2 requests per
second) still reaches the backend.

On 2026-12-20, the limit was split into two zones, so that a page with many
proof images doesn't count against the API:

* `prices` for `/api/`: 120 r/m, burst 120 (unchanged)
* `prices-web` for the rest (frontend, proof images, data dumps): 240 r/m,
  burst 120, like obf / opf / opff

## Recurrence: 2026-12-21

The backend throttling was removed on 2026-12-20 (release 1.125.0,
https://github.com/openfoodfacts/open-prices/pull/1765), so the proxy limit
was the only one left. The scraper still sent its 2 allowed searches per
second all day, and that was enough to saturate the gunicorn workers: from
08h to 16h, the API took 2 to 8 seconds on average, and up to ~18 seconds
for the product prices query of the mobile app.

The scraper was the top backend consumer in every slow hour. The other
queries were fast in themselves (0.2 ms with `EXPLAIN ANALYZE` for the
product prices query): the time was spent waiting for a free worker.

On scaleway-proxy, the `main` log format ends with `[$upstream_response_time]`,
so the backend time can be summed per hour, per endpoint or per IP:

```bash
# response time per hour (requests rejected by the proxy excluded)
awk '{rt=$NF; gsub(/[][]/,"",rt); if (rt=="-") next; split($4,t,":"); h=t[2]; n[h]++; s[h]+=rt; if (rt+0>5) slow[h]++} END {for (h in n) printf "%sh n=%d avg=%.2fs over5s=%d\n", h, n[h], s[h]/n[h], slow[h]}' /var/log/nginx/prices.log | sort
# backend time per IP for a given hour (replace 13 with the hour, use $7 instead of $1 for the URL)
awk '{rt=$NF; gsub(/[][]/,"",rt); if (rt=="-") next; split($4,t,":"); if (t[2]!="13") next; s[$1]+=rt; n[$1]++} END {for (k in s) printf "%8.0fs %6d %s\n", s[k], n[k], k}' /var/log/nginx/prices.log | sort -rn | head
```

## fail2ban: 2026-12-21

A dedicated jail bans the clients that keep getting errors, with the same
rule for everyone: `confs/scaleway-proxy/fail2ban/jail.d/nginx-prices-bad-codes.local`.

* the existing `nginx-bad-codes` filter (401, 403, 429) on `prices.log`,
  with `backend = auto` so that it reads the log file
* banned for 1 day after 300 errors in 10 minutes: a client that waits and
  retries after a 429 stays far below. On the logs, only the scraper was
  above this threshold
* the same `ignoreip` list as `nginx-bad-codes`
* no `ignoreregex` on the referer: it would ignore the 429s too, so a
  scraper could bypass the jail with a fake referer
* a ban applies to all the sites behind the proxy

Installed with:

```bash
fail2ban-regex /var/log/nginx/prices.log /etc/fail2ban/filter.d/nginx-bad-codes.conf | grep -A3 '^Lines'
ln -s /opt/openfoodfacts-infrastructure/confs/scaleway-proxy/fail2ban/jail.d/nginx-prices-bad-codes.local /etc/fail2ban/jail.d/
fail2ban-client -t && fail2ban-client reload
fail2ban-client status nginx-prices-bad-codes
```

## JSON 429: 2026-12-21

nginx's default 429 is an HTML page without `Retry-After` nor CORS headers, so
cross-origin web apps calling the API see a CORS error instead of a 429.
`location /api/` now uses `error_page 429 @rate_limited`, a block copied from
`openfoodfacts.org`: a JSON body linking to the API docs, `Retry-After: 60`,
and the CORS headers of `snippets/error-cors-headers.conf`. The rest of the
site keeps the default 429.

A burst of 120 lets ~120 requests through at once, then the rate (2 per
second on the API). To check, from the proxy (fail2ban never bans the
machine's own addresses):

```bash
seq 300 | xargs -P 20 -I{} curl -sk -i --resolve prices.openfoodfacts.org:443:127.0.0.1 https://prices.openfoodfacts.org/api/v1/status | grep -iE '^HTTP|^retry-after|^access-control-allow-origin' | sort | uniq -c
```

## Action Items

* Add the `$deny_user_agents` check to `prices.openfoodfacts.org`
* The `ignoreip` list is copied from `nginx-bad-codes`: it could move to a
  `[DEFAULT]` section in `common/fail2ban/jail.d/`, so every jail inherits it
* Other Open Prices items (monitoring, backups, docs):
  https://github.com/openfoodfacts/openfoodfacts-infrastructure/issues/762
