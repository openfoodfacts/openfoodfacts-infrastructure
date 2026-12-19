# Open Prices API slow / partly down: scraper on /api/v1/products

**Date**: 2026-12-15 (recurrences on 2026-12-17 and 2026-12-18)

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
docker logs --since 2h open_prices-nginx-1 2>&1 | grep -v '\[error\]' | awk -F'"' '{print $8 " | " $6}' | sort | uniq -c | sort -rn | head -20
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

## Action Items

* Ban the IPs that keep hitting the limit with fail2ban: a dedicated jail
  using the built-in `nginx-limit-req` filter on `prices.errors.log`
  (`ngx_limit_req_zones="prices"`), so it only counts the requests rejected
  by the proxy, not the backend 429s or the API's 401 / 403. Set `maxretry`
  from the worst hour per IP, well above the integrations. The existing
  `nginx-bad-codes` jail doesn't watch `prices.log`, and its threshold
  (20 per hour) is far too low for an API
* Then remove the backend throttling, so the limit is only on the proxy.
  Without it, the scraper gets 2 requests per second if it handles the 429s:
  check in Sentry that `/api/v1/products` stays fast, otherwise lower the
  rate to 60 r/m
* Add the `$deny_user_agents` check to `prices.openfoodfacts.org`
* Other Open Prices items (monitoring, backups, docs):
  https://github.com/openfoodfacts/openfoodfacts-infrastructure/issues/762
