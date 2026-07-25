#!/usr/bin/env python3
"""Mass registration orchestrator.

Goals:
  - Each domain: 1000 accounts via --extra chunks
  - Domains alternate every 50 accounts
  - Isolated reg-proxy node rotation every N accounts
  - Never touch Clash Verge (7897); only reg-proxy 17987
  - Resume via state file
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # repo root
REG_DIR = ROOT  # package root in this lab snapshot
REG_PROXY = Path(__file__).resolve().parent
CONFIG = REG_DIR / "config.json"
STATE = REG_PROXY / "mass_state.json"
LOG_DIR = REG_PROXY / "mass-logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

DOMAINS = ["example-domain-a.test", "example-domain-b.test"]
TARGET_PER_DOMAIN = 1000
CHUNK_PER_DOMAIN = 50
# Prefer 1 account per node then rotate — lowers IdP Access-denied / rate limit
# vs 2+/node continuous mint on the same exit.
ACCOUNTS_PER_NODE = 1
# Cool-down after each account batch before next node switch (seconds)
BETWEEN_NODE_SLEEP_S = 3.0
PREFERRED_NODES_FILE = REG_PROXY / "working_unique_nodes.txt"
ROTATE_PY = REG_PROXY / "rotate.py"
POOL_FILE = REG_DIR / "us_proxies_working.txt"
MIXED = "http://127.0.0.1:17987"

# Drop C-tier / flaky labels (trial_20x2): 法国/瑞典/英国(非家宽)/美国02/直连/IPv6
SKIP_NODES = re.compile(
    r"直连|IPv6|法国|瑞典|美国02\b|"
    r"\[红杏\]🇬🇧 英国$|\[红杏\]🇬🇧 英国\s*$",
    re.I,
)


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg: str, logf: Path | None = None) -> None:
    line = f"[{now()}] {msg}"
    print(line, flush=True)
    if logf:
        with logf.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")


def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def save_config(cfg: dict) -> None:
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def patch_config(domain: str) -> None:
    cfg = load_config()
    cfg["defaultDomains"] = domain
    cfg["email_provider"] = "cloudflare"
    cfg["cloudflare_mail_mode"] = "cloud-mail"
    cfg["email_local_part_style"] = "student"
    cfg["register_threads"] = 1
    # Slightly slower pace: reduce IdP token mint pressure (Access denied).
    # scale=1 so ranges are literal seconds.
    cfg["register_pace_enabled"] = True
    cfg["register_pace_scale"] = 1.0
    cfg["register_pace_between_accounts_s"] = [5.0, 10.0]
    cfg["register_pace_after_email_s"] = [0.5, 1.2]
    cfg["register_pace_after_code_s"] = [0.4, 1.0]
    cfg["register_pace_profile_read_s"] = [0.6, 1.4]
    cfg["register_pace_post_turnstile_s"] = [0.5, 1.2]
    cfg["register_pace_pre_submit_s"] = [0.5, 1.2]
    cfg["register_pace_post_sso_s"] = [0.8, 1.8]
    cfg["register_pace_device_flow_pre_s"] = [1.0, 2.5]
    cfg["register_pace_turnstile_auto_s"] = [1.2, 2.5]
    cfg["register_pace_turnstile_post_click_s"] = [1.8, 3.5]
    cfg["code_poll_interval"] = 2
    cfg["code_poll_timeout"] = 120
    cfg["register_browser_background"] = True
    cfg["register_browser_background_mode"] = "headless"
    cfg["local_build_device_flow"] = True
    cfg["grok2api_auto_add_build"] = True
    cfg["grok2api_auto_add_remote"] = True
    cfg["proxy"] = MIXED
    cfg["proxy_pool_enabled"] = True
    cfg["proxy_pool_file"] = "us_proxies_working.txt"
    cfg["proxy_pool_mode"] = "random"
    save_config(cfg)


def accounts_file_for(domain: str) -> Path:
    safe = domain.replace(".", "_")
    return REG_DIR / "output" / f"mass_{safe}.txt"


def count_lines(path: Path) -> int:
    if not path.is_file():
        return 0
    return sum(
        1
        for ln in path.read_text(encoding="utf-8", errors="ignore").splitlines()
        if ln.strip()
    )


def load_nodes() -> list[str]:
    if not PREFERRED_NODES_FILE.exists():
        return []
    nodes = []
    for ln in PREFERRED_NODES_FILE.read_text(encoding="utf-8").splitlines():
        n = ln.strip()
        if not n or SKIP_NODES.search(n):
            continue
        nodes.append(n)
    return nodes


def switch_node(name: str, master: Path) -> bool:
    r = subprocess.run(
        [sys.executable, str(ROTATE_PY), "switch", name],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if r.stdout:
        for line in r.stdout.splitlines():
            log(line, master)
    if r.returncode != 0:
        log(f"[!] switch failed: {name} rc={r.returncode}", master)
        return False
    return True


def write_pool() -> None:
    """Only isolated reg-proxy mixed port — clean URLs, no free proxies."""
    lines = [MIXED] * 12
    POOL_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_register(extra: int, accounts_file: Path, master: Path) -> tuple[int, dict]:
    cmd = [
        "uv",
        "run",
        "python",
        "-u",
        "register_cli.py",
        "--extra",
        str(extra),
        "--threads",
        "1",
        "--accounts-file",
        str(accounts_file),
    ]
    log(f"[reg] {' '.join(cmd)}", master)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_log = LOG_DIR / f"run_{stamp}.log"
    with run_log.open("w", encoding="utf-8") as lf:
        proc = subprocess.Popen(
            cmd,
            cwd=str(REG_DIR),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        assert proc.stdout is not None
        buf: list[str] = []
        for line in proc.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            lf.write(line)
            lf.flush()
            buf.append(line)
        rc = proc.wait()
    text = "".join(buf)
    m = re.search(
        r"build_clean=(\d+)\s+build_bot=(\d+)\s+web_only=(\d+)\s+error=(\d+)",
        text,
    )
    stats = {
        "build_clean": int(m.group(1)) if m else 0,
        "build_bot": int(m.group(2)) if m else 0,
        "web_only": int(m.group(3)) if m else 0,
        "error": int(m.group(4)) if m else 0,
        "rc": rc,
        "log": str(run_log),
    }
    return rc, stats


def ensure_reg_proxy(master: Path) -> None:
    try:
        import urllib.request

        req = urllib.request.Request(
            "http://127.0.0.1:19097/version",
            headers={"Authorization": "Bearer reg-only-secret"},
        )
        with urllib.request.urlopen(req, timeout=4) as resp:
            resp.read()
        return
    except Exception:
        log("[reg-proxy] API down → start.ps1", master)
        subprocess.run(
            [
                "powershell",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(REG_PROXY / "start.ps1"),
            ],
            check=False,
        )
        time.sleep(2)


def domain_done(state: dict, domain: str) -> int:
    return int((state.get("domain_done") or {}).get(domain, 0))


def set_domain_done(state: dict, domain: str, n: int) -> None:
    state.setdefault("domain_done", {})[domain] = int(n)


def main() -> int:
    master = LOG_DIR / f"mass_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    state = load_json(
        STATE,
        {
            "domain_done": {d: 0 for d in DOMAINS},
            "totals": {"build_clean": 0, "web_only": 0, "error": 0, "build_bot": 0},
            "rounds": 0,
        },
    )
    # seed done from accounts files if higher
    for d in DOMAINS:
        af = accounts_file_for(d)
        n = count_lines(af)
        if n > domain_done(state, d):
            set_domain_done(state, d, n)

    nodes = load_nodes()
    if not nodes:
        log("[!] no working nodes; abort", master)
        return 1
    node_idx = 0

    log(
        f"START domains={DOMAINS} target={TARGET_PER_DOMAIN} chunk={CHUNK_PER_DOMAIN} "
        f"nodes={len(nodes)} proxy=reg-proxy-only state={STATE}",
        master,
    )
    for d in DOMAINS:
        log(f"  progress {d}: {domain_done(state, d)}/{TARGET_PER_DOMAIN}", master)

    ensure_reg_proxy(master)
    write_pool()

    while True:
        remaining = {
            d: max(0, TARGET_PER_DOMAIN - domain_done(state, d)) for d in DOMAINS
        }
        if all(v == 0 for v in remaining.values()):
            log("ALL DOMAINS COMPLETE", master)
            break

        for domain in DOMAINS:
            need = remaining[domain]
            if need <= 0:
                continue

            chunk = min(CHUNK_PER_DOMAIN, need)
            log(
                f"=== DOMAIN {domain} chunk={chunk} "
                f"done={domain_done(state, domain)}/{TARGET_PER_DOMAIN} ===",
                master,
            )
            patch_config(domain)
            af = accounts_file_for(domain)
            af.parent.mkdir(parents=True, exist_ok=True)
            if not af.exists():
                af.write_text("", encoding="utf-8")

            left = chunk
            while left > 0:
                n_acc = min(ACCOUNTS_PER_NODE, left)
                node = nodes[node_idx % len(nodes)]
                node_idx += 1
                log(f"-- node={node} extra={n_acc} --", master)
                switch_node(node, master)
                write_pool()

                before = count_lines(af)
                rc, stats = run_register(n_acc, af, master)
                after = count_lines(af)
                gained = max(0, after - before)
                set_domain_done(state, domain, after)
                for k in ("build_clean", "build_bot", "web_only", "error"):
                    state["totals"][k] = int(state["totals"].get(k, 0)) + int(
                        stats.get(k, 0)
                    )
                state["rounds"] = int(state.get("rounds", 0)) + 1
                state["last"] = {
                    "domain": domain,
                    "node": node,
                    "stats": stats,
                    "gained_lines": gained,
                    "ts": now(),
                }
                save_json(STATE, state)
                log(
                    f"[done] domain={domain} rc={rc} gained_lines={gained} "
                    f"stats={stats} total_done={after}/{TARGET_PER_DOMAIN} "
                    f"totals={state['totals']}",
                    master,
                )
                left -= n_acc
                # Cool-down between node hops (IdP rate / TLS recovery)
                time.sleep(float(BETWEEN_NODE_SLEEP_S))

            remaining[domain] = max(0, TARGET_PER_DOMAIN - domain_done(state, domain))

    log(f"FINAL totals={state.get('totals')} state={STATE}", master)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
