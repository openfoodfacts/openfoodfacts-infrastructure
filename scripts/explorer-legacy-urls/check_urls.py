#!/usr/bin/env python3
"""Check legacy URL redirects against a running host.

    OFF_NET_AUTH=off:off ./check_urls.py https://openfoodfacts.net
    ./check_urls.py http://127.0.0.1:8080
"""

from __future__ import annotations

import argparse
import base64
import os
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urljoin, urlparse

TSV = Path(__file__).with_name("urls.tsv")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", help="Server origin, for example https://openfoodfacts.net")
    parser.add_argument("--tsv", default=str(TSV))
    parser.add_argument("--insecure", action="store_true")
    return parser.parse_args()


def opener(insecure: bool):
    context = ssl._create_unverified_context() if insecure else ssl.create_default_context()
    return urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=context),
        NoRedirect,
    )


def request(client, url: str, auth: str | None):
    headers = {"User-Agent": "off-legacy-url-check"}
    if auth:
        token = base64.b64encode(auth.encode()).decode()
        headers["Authorization"] = f"Basic {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        response = client.open(req, timeout=20)
        return response.status, response.headers.get("Location"), response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", "replace") if error.fp else ""
        return error.code, error.headers.get("Location"), body


def normalize_location(origin: str, location: str | None) -> str:
    if not location:
        return ""
    parsed_origin = urlparse(origin)
    absolute = urljoin(origin.rstrip("/") + "/", location)
    parsed = urlparse(absolute)
    # nginx $host drops the port, so local checks still count as same-origin.
    if parsed.scheme != parsed_origin.scheme or parsed.hostname != parsed_origin.hostname:
        return absolute
    path = parsed.path or "/"
    return path + (f"?{parsed.query}" if parsed.query else "")


def main():
    args = parse_args()
    origin = args.origin.rstrip("/")
    auth = os.environ.get("OFF_NET_AUTH")
    client = opener(args.insecure)
    failed = 0
    checked = 0

    for line in Path(args.tsv).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        path, expected_status, expected_location, expected_backend = (line.split("\t") + ["", "", ""])[:4]
        status, location, body = request(client, origin + path, auth)
        got_location = normalize_location(origin, location)
        got_backend = body.strip()
        checked += 1
        ok = str(status) == expected_status and got_location == expected_location
        # Local stubs mark the backend in the body. Live responses skip this.
        if ok and expected_backend and got_backend in {"po", "explorer"}:
            ok = got_backend == expected_backend
        if not ok:
            failed += 1
            print(
                f"FAIL {path}\n"
                f"  expected {expected_status} {expected_location} {expected_backend}\n"
                f"  got      {status} {got_location or location or ''} {got_backend}"
            )
        else:
            print(f"OK   {path} -> {status} {got_location}".rstrip())

    print(f"{checked - failed}/{checked} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
