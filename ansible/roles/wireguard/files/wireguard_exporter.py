#!/usr/bin/env python3
"""Minimal Prometheus exporter for WireGuard.

Reads ``wg show all dump`` and exposes peer handshake and transfer metrics.
It only uses the Python standard library so that no external binary has to be
downloaded on the servers.
"""

import argparse
import json
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def escape_label(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def load_peer_names(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as peers_file:
            data = json.load(peers_file)
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
    except (OSError, ValueError):
        pass
    return {}


def collect(wg_binary: str, peers_file: str) -> str:
    names = load_peer_names(peers_file)
    lines = []

    lines.append("# HELP wireguard_wg_command_success Whether `wg show all dump` succeeded (1) or not (0).")
    lines.append("# TYPE wireguard_wg_command_success gauge")

    try:
        result = subprocess.run(
            [wg_binary, "show", "all", "dump"],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        dump = result.stdout
        lines.append("wireguard_wg_command_success 1")
    except (OSError, subprocess.SubprocessError):
        lines.append("wireguard_wg_command_success 0")
        return "\n".join(lines) + "\n"

    lines.append("# HELP wireguard_interface_up WireGuard interface is configured (1).")
    lines.append("# TYPE wireguard_interface_up gauge")
    lines.append("# HELP wireguard_peer_last_handshake_seconds Unix timestamp of the last handshake with a peer.")
    lines.append("# TYPE wireguard_peer_last_handshake_seconds gauge")
    lines.append("# HELP wireguard_peer_receive_bytes_total Bytes received from a peer.")
    lines.append("# TYPE wireguard_peer_receive_bytes_total counter")
    lines.append("# HELP wireguard_peer_transmit_bytes_total Bytes transmitted to a peer.")
    lines.append("# TYPE wireguard_peer_transmit_bytes_total counter")

    for raw_line in dump.splitlines():
        fields = raw_line.split("\t")
        if len(fields) == 5:
            interface = escape_label(fields[0])
            lines.append(f'wireguard_interface_up{{interface="{interface}"}} 1')
        elif len(fields) >= 9:
            interface = escape_label(fields[0])
            public_key = fields[1]
            peer = escape_label(names.get(public_key, public_key))
            public_key_label = escape_label(public_key)
            labels = f'interface="{interface}",peer="{peer}",public_key="{public_key_label}"'
            try:
                handshake = int(fields[5])
                received = int(fields[6])
                transmitted = int(fields[7])
            except ValueError:
                continue
            lines.append(f"wireguard_peer_last_handshake_seconds{{{labels}}} {handshake}")
            lines.append(f"wireguard_peer_receive_bytes_total{{{labels}}} {received}")
            lines.append(f"wireguard_peer_transmit_bytes_total{{{labels}}} {transmitted}")

    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    wg_binary = "wg"
    peers_file = "/etc/wireguard/wireguard-peers.json"

    def do_GET(self):  # noqa: N802
        if self.path not in ("/", "/metrics"):
            self.send_response(404)
            self.end_headers()
            return
        body = collect(self.wg_binary, self.peers_file).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))


def main() -> None:
    parser = argparse.ArgumentParser(description="Prometheus exporter for WireGuard")
    parser.add_argument("--listen", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=9586)
    parser.add_argument("--peers-file", default="/etc/wireguard/wireguard-peers.json")
    parser.add_argument("--wg-binary", default="wg")
    args = parser.parse_args()

    Handler.wg_binary = args.wg_binary
    Handler.peers_file = args.peers_file
    server = ThreadingHTTPServer((args.listen, args.port), Handler)
    server.serve_forever()


if __name__ == "__main__":
    main()
