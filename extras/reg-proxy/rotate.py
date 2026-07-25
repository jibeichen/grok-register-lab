#!/usr/bin/env python3
"""Rotate nodes on the *isolated* register-only mihomo instance.

Never talks to Clash Verge (9097). Uses API 19097 only.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
API = "http://127.0.0.1:19097"
SECRET = "reg-only-secret"
GROUP = "PROXY"
MIXED = "http://127.0.0.1:17987"
POOL_FILE = Path(r"./grok-register\us_proxies_working.txt")
US_FILE = ROOT / "us_nodes.txt"

SKIP = re.compile(
    r"剩余流量|套餐到期|自动选择|故障转移|DIRECT|REJECT|AUTO|PROXY|US-POOL|"
    r"电报|github|使用前|更新|公告",
    re.I,
)
US_HINT = re.compile(
    r"美国|美國|USA|\bUS\b|加拿大|Canada|英国|英國|\bUK\b|原生|直连|家宽|旧金山",
    re.I,
)


def headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {SECRET}",
        "Content-Type": "application/json",
    }


def api(path: str, method: str = "GET", body: dict | None = None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        f"{API}{path}",
        data=data,
        headers=headers(),
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            raw = resp.read()
            if not raw:
                return {}
            return json.loads(raw.decode())
    except urllib.error.HTTPError as exc:
        err_body = exc.read()[:200]
        print(f"[reg-proxy] HTTP {exc.code} {path}: {err_body!r}")
        return None
    except Exception as exc:  # noqa: BLE001
        print(f"[reg-proxy] API error {path}: {exc}")
        return None


def list_group_nodes(group: str = GROUP) -> tuple[list[str], str]:
    data = api(f"/proxies/{urllib.parse.quote(group)}")
    if not data or not isinstance(data, dict):
        return [], ""
    return list(data.get("all") or []), str(data.get("now") or "")


def real_nodes(names: list[str]) -> list[str]:
    return [n for n in names if n and not SKIP.search(n)]


def us_nodes(names: list[str]) -> list[str]:
    if US_FILE.exists():
        curated = [
            ln.strip()
            for ln in US_FILE.read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        if curated:
            live = set(names) if names else set(curated)
            hit = [n for n in curated if n in live]
            return hit or curated
    return [n for n in names if US_HINT.search(n)]


def switch(node: str, group: str = GROUP) -> bool:
    data = api(
        f"/proxies/{urllib.parse.quote(group)}",
        method="PUT",
        body={"name": node},
    )
    ok = data is not None
    if ok:
        print(f"[reg-proxy] switched {group} → {node}")
        time.sleep(0.4)
    return ok


def write_pool(nodes: list[str], current: str) -> None:
    # IMPORTANT: proxyutil does not strip inline comments — URL line must be clean.
    # Keep only pure proxy URLs. Node name is logged separately by rotate.py.
    count = max(1, len(nodes) or 1)
    lines = [MIXED] * count
    POOL_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"[reg-proxy] pool → {POOL_FILE} ({count} clean URLs, current={current})"
    )


def egress_ip() -> str:
    try:
        proxy_handler = urllib.request.ProxyHandler({"http": MIXED, "https": MIXED})
        opener = urllib.request.build_opener(proxy_handler)
        with opener.open("https://httpbin.org/ip", timeout=15) as resp:
            data = json.loads(resp.read().decode())
            return str(data.get("origin") or "")
    except Exception as exc:  # noqa: BLE001
        return f"ERR:{exc}"


def cmd_list(_: argparse.Namespace) -> int:
    all_nodes, now = list_group_nodes()
    nodes = real_nodes(all_nodes)
    us = us_nodes(nodes)
    print(f"API: {API}  group={GROUP}  now={now}")
    print(f"nodes: {len(nodes)}  us/ca/uk priority: {len(us)}")
    for n in nodes:
        mark = " ★" if n in us else ""
        cur = " (current)" if n == now else ""
        print(f"  {n}{mark}{cur}")
    return 0


def cmd_switch(args: argparse.Namespace) -> int:
    all_nodes, now = list_group_nodes()
    nodes = real_nodes(all_nodes)
    us = us_nodes(nodes)
    pool = us or nodes
    if not pool:
        print("[reg-proxy] no nodes; is isolated mihomo running? (start.ps1)")
        return 1

    if args.name:
        target = args.name
    else:
        candidates = [n for n in pool if n != now] or pool
        target = random.choice(candidates)

    if not switch(target):
        return 1
    write_pool(pool, target)
    if args.check:
        print(f"[reg-proxy] egress IP: {egress_ip()}")
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    all_nodes, _ = list_group_nodes()
    nodes = real_nodes(all_nodes)
    us = us_nodes(nodes)
    targets = us if not args.all else nodes
    if not targets:
        print("[reg-proxy] no targets")
        return 1

    print(f"scanning {len(targets)} nodes via {MIXED} ...")
    results: list[tuple[str, str]] = []
    seen_ip: dict[str, list[str]] = {}
    for n in targets:
        if not switch(n):
            results.append((n, "SWITCH_FAIL"))
            continue
        ip = egress_ip()
        results.append((n, ip))
        if ip and not ip.startswith("ERR"):
            seen_ip.setdefault(ip, []).append(n)
        print(f"  {n:40} → {ip}")

    print("\nunique egress IPs:")
    for ip, names in sorted(seen_ip.items()):
        print(f"  {ip}: {len(names)} node(s) → {', '.join(names[:5])}")
        if len(names) > 5:
            print(f"           ... +{len(names) - 5} more")

    good = [n for n, ip in results if ip and not str(ip).startswith("ERR") and ip != "SWITCH_FAIL"]
    uniq: list[str] = []
    used: set[str] = set()
    for n, ip in results:
        if not ip or str(ip).startswith("ERR") or ip == "SWITCH_FAIL":
            continue
        if ip in used:
            continue
        used.add(ip)
        uniq.append(n)

    out = ROOT / "working_unique_nodes.txt"
    out.write_text("\n".join(uniq) + "\n", encoding="utf-8")
    print(f"\nworking={len(good)} unique_ip={len(uniq)} → {out}")
    if uniq:
        write_pool(uniq, uniq[0])
        switch(uniq[0])
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Isolated reg-proxy node tools")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="List nodes on isolated instance")
    p_list.set_defaults(func=cmd_list)

    p_sw = sub.add_parser("switch", help="Switch node + write register pool file")
    p_sw.add_argument("name", nargs="?", help="Node name (default: random US)")
    p_sw.add_argument("--check", action="store_true", help="Probe egress IP")
    p_sw.set_defaults(func=cmd_switch)

    p_scan = sub.add_parser("scan", help="Probe each US node egress IP")
    p_scan.add_argument("--all", action="store_true", help="Scan all nodes, not only US")
    p_scan.set_defaults(func=cmd_scan)

    args = ap.parse_args()
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
