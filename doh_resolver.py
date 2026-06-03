#!/usr/bin/env python3
"""DoH DNS resolver - resolves domains via DNS-over-HTTPS."""

import argparse
import json
import os
import sys
from datetime import datetime
from urllib.parse import urlsplit
from urllib.request import urlopen, Request
from urllib.error import URLError


def read_doh_servers(path="dns.ini"):
    servers = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith(("#", ";")):
                servers.append(line.rstrip("/"))
    return servers


def read_domains(path="domain.txt"):
    domains = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                domains.append(line)
    return domains


def doh_query(server, name, qtype):
    parts = urlsplit(server)
    base = f"{parts.scheme}://{parts.netloc}"
    paths = [parts.path, "/resolve"] if parts.path != "/resolve" else [parts.path]
    for path in paths:
        url = f"{base}{path}?name={name}&type={qtype}"
        req = Request(url, headers={"Accept": "application/dns-json"})
        try:
            with urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read())
            return data
        except (URLError, OSError, json.JSONDecodeError):
            continue
    return None


def resolve(servers, name, ip_version):
    qtypes = {"4": [1], "6": [28], "all": [1, 28]}
    types = qtypes[ip_version]

    for server in servers:
        for qt in types:
            data = doh_query(server, name, qt)
            if data and "Answer" in data:
                for answer in data["Answer"]:
                    if answer.get("type") == qt:
                        return answer["data"]
    return ""


def main():
    parser = argparse.ArgumentParser(description="Resolve domains via DoH")
    parser.add_argument("-4", dest="ipv4", action="store_true", help="IPv4 only")
    parser.add_argument("-6", dest="ipv6", action="store_true", help="IPv6 only")
    args = parser.parse_args()

    if args.ipv4 and args.ipv6:
        print("error: -4 and -6 cannot be used together", file=sys.stderr)
        sys.exit(1)

    ip_version = "4" if args.ipv4 else ("6" if args.ipv6 else "all")

    servers = read_doh_servers()
    if not servers:
        print("error: no DoH servers found in dns.ini", file=sys.stderr)
        sys.exit(1)

    domains = read_domains()
    if not domains:
        print("error: no domains found in domain.txt", file=sys.stderr)
        sys.exit(1)

    results = {}
    for domain in domains:
        ip = resolve(servers, domain, ip_version)
        results[domain] = ip
        print(f"{domain} -> {ip}")

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    out_name = f"ip_{timestamp}.txt"

    if os.path.exists(out_name):
        answer = input(f"{out_name} already exists. Overwrite? (y/N): ").strip().lower()
        if answer != "y":
            print("aborted", file=sys.stderr)
            sys.exit(1)

    with open(out_name, "w", encoding="utf-8") as f:
        for domain, ip in results.items():
            f.write(f"{domain}={ip}\n")

    print(f"\nsaved to {out_name}")


if __name__ == "__main__":
    main()
