#!/usr/bin/env bash
# Local redirect check with stub Explorer and Product Opener backends.
set -euo pipefail

root=$(cd "$(dirname "$0")/../.." && pwd)
confd="$root/confs/ovh1-reverse-proxy/nginx/conf.d"
site="$root/confs/ovh1-reverse-proxy/nginx/sites-enabled/beta.openfoodfacts.net.conf"
workdir=$(mktemp -d)
trap 'docker rm -f off-legacy-nginx >/dev/null 2>&1 || true; rm -rf "$workdir"' EXIT

python3 "$root/scripts/explorer-legacy-urls/test_generate_maps.py"

mkdir -p "$workdir/conf.d"
cp "$confd/off_legacy_urls.conf" "$confd/off_legacy_facets.map" "$confd/off_legacy_texts.map" "$workdir/conf.d/"

# Rebuild a TLS-free copy of the beta server that talks to local stubs.
python3 - "$site" "$workdir/beta.conf" <<'PY'
from pathlib import Path
import sys
src = Path(sys.argv[1]).read_text()
# Keep the HTTPS server body, drop listen/ssl/http2/http3/certbot lines.
out = []
in_https = False
for line in src.splitlines():
    if line.startswith("server {"):
        in_https = True
        out.append("server {")
        out.append("    listen 8080;")
        continue
    if in_https and line.startswith("server {"):
        break
    if not in_https:
        continue
    stripped = line.strip()
    if stripped.startswith(("listen ", "ssl_", "include /etc/letsencrypt", "http2 ", "http3 ", "add_header Alt-Svc")):
        continue
    if "auth_basic" in stripped:
        continue
    line = line.replace("http://10.1.0.200:80", "http://127.0.0.1:18080")
    line = line.replace("http://10.1.0.200:3000", "http://127.0.0.1:13000")
    line = line.replace("https://$host", "http://$host")
    out.append(line)
    if line == "}":
        break
Path(sys.argv[2]).write_text("\n".join(out) + "\n")
PY

cat > "$workdir/nginx.conf" <<'EOF'
worker_processes 1;
error_log /tmp/nginx-error.log warn;
pid /tmp/nginx.pid;
events { worker_connections 64; }
http {
    log_format main '$remote_addr $request';
    access_log off;
    include /etc/nginx/conf.d/*.conf;
    server {
        listen 18080;
        location / { default_type text/plain; return 200 "po\n"; }
    }
    server {
        listen 13000;
        location / { default_type text/plain; return 200 "explorer\n"; }
    }
    include /tmp/beta.conf;
}
EOF

docker rm -f off-legacy-nginx >/dev/null 2>&1 || true
docker run -d --name off-legacy-nginx \
    -p 18080:8080 \
    -v "$workdir/nginx.conf:/etc/nginx/nginx.conf:ro" \
    -v "$workdir/beta.conf:/tmp/beta.conf:ro" \
    -v "$workdir/conf.d:/etc/nginx/conf.d:ro" \
    nginx:stable >/dev/null

for _ in $(seq 1 40); do
    if curl -sf -o /dev/null http://127.0.0.1:18080/; then
        break
    fi
    sleep 0.25
done

if ! docker exec off-legacy-nginx nginx -t; then
    echo "----- generated beta.conf -----"
    cat "$workdir/beta.conf"
    docker logs off-legacy-nginx || true
    exit 1
fi

if ! curl -sf -o /dev/null http://127.0.0.1:18080/; then
    echo "nginx did not become ready"
    cat "$workdir/beta.conf"
    docker logs off-legacy-nginx || true
    exit 1
fi

python3 "$root/scripts/explorer-legacy-urls/check_urls.py" http://127.0.0.1:18080
