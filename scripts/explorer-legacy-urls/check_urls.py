#!/usr/bin/env python3
"""Check the redirects listed in urls.tsv against a server.

    ./check_urls.py https://openfoodfacts.net

Only redirects are checked by default. With --all, the URLs that must not be redirected
are requested too. Set OFF_AUTH=user:password if the server asks for a login.
"""

import base64
import os
import sys
from http.client import HTTPConnection, HTTPSConnection
from pathlib import Path
from urllib.parse import urlsplit


def main():
    args = [arg for arg in sys.argv[1:] if arg != "--all"]
    if len(args) != 1:
        sys.exit(__doc__)
    base = urlsplit(args[0])
    connection_class = HTTPSConnection if base.scheme == "https" else HTTPConnection
    headers = {"User-Agent": "off-legacy-url-check"}
    if auth := os.environ.get("OFF_AUTH"):
        headers["Authorization"] = "Basic " + base64.b64encode(auth.encode()).decode()

    checked = failed = 0
    for line in Path(__file__).with_name("urls.tsv").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        path, status, target = line.split("\t")
        if target == "-":
            if "--all" not in sys.argv:
                continue
            target = ""
        connection = connection_class(base.netloc, timeout=10)
        connection.request("GET", path, headers=headers)
        response = connection.getresponse()
        location = response.getheader("Location", "")
        connection.close()
        # Relative targets are on the same server. The nginx config always redirects to https.
        if target.startswith("/"):
            for origin in (f"{base.scheme}://{base.netloc}", f"https://{base.hostname}"):
                if location.startswith(f"{origin}/"):
                    location = location.removeprefix(origin)
        checked += 1
        if (str(response.status), location) != (status, target):
            failed += 1
            print(f"FAIL {path}: got {response.status} {location}, expected {status} {target}")
    print(f"{checked - failed}/{checked} OK")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
