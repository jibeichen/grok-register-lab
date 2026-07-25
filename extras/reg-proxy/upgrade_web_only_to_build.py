#!/usr/bin/env python3
"""Batch upgrade mass web_only accounts → Build via Device Flow.

Skips emails that already have a local Build OAuth seed under
``grok-register/output/build_auths/``.

Uses isolated reg-proxy (17987) by default — does not touch Clash Verge.

Usage (use grok-register venv — system Python lacks camoufox):

  cd ./grok-register
  .\\.venv\\Scripts\\python.exe -u ./reg-proxy\\upgrade_web_only_to_build.py --limit 5 --dry-run
  .\\.venv\\Scripts\\python.exe -u ./reg-proxy\\upgrade_web_only_to_build.py --limit 20
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REG_DIR = ROOT
GUI_DIR = ROOT  # CPA optional; same root in lab snapshot
REG_PROXY = Path(__file__).resolve().parent
LOG_DIR = REG_PROXY / "mass-logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_ACCOUNTS = [
    REG_DIR / "output" / "mass_domain_a.txt",
    REG_DIR / "output" / "mass_domain_b.txt",
]
BUILD_AUTH_DIR = REG_DIR / "output" / "build_auths"
MIXED = "http://127.0.0.1:17987"

os.chdir(str(REG_DIR))
sys.path.insert(0, str(REG_DIR))
sys.path.insert(0, str(GUI_DIR))

from grok_register import app as reg  # noqa: E402
from grok_register.app import (  # noqa: E402
    _export_cpa_and_sub_from_build_seed,
    config,
    load_config,
)
from grok_register.sso_build import (  # noqa: E402
    SSOBuildError,
    access_token_has_bot_flag,
    build_grok2api_import_document,
    convert_sso_to_build,
    normalize_sso_token,
    save_build_auth,
)


def now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def log(msg: str, logf: Path | None = None) -> None:
    line = f"[{now()}] {msg}"
    print(line, flush=True)
    if logf:
        with logf.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")


def existing_build_emails() -> set[str]:
    found: set[str] = set()
    if not BUILD_AUTH_DIR.is_dir():
        return found
    for p in BUILD_AUTH_DIR.glob("*.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            # filename often is email.json
            stem = p.stem
            if "@" in stem:
                found.add(stem.lower())
            continue
        email = str(data.get("email") or data.get("name") or "").strip().lower()
        if email and "@" in email:
            found.add(email)
        elif "@" in p.stem:
            found.add(p.stem.lower())
    return found


def read_accounts(paths: list[Path], skip: set[str]) -> list[dict]:
    out: list[dict] = []
    seen: set[str] = set()
    for path in paths:
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or "----" not in line:
                continue
            parts = line.split("----")
            if len(parts) < 3:
                continue
            email = parts[0].strip()
            key = email.lower()
            if not email or key in skip or key in seen:
                continue
            sso = normalize_sso_token(parts[2].strip())
            if not sso:
                continue
            seen.add(key)
            out.append(
                {
                    "email": email,
                    "password": parts[1].strip(),
                    "sso": sso,
                    "source": str(path),
                }
            )
    return out


def import_to_grok2api(seed: dict, email: str, logf: Path | None) -> bool:
    import requests as std_requests

    base = str(config.get("grok2api_remote_base") or "http://127.0.0.1:8000").strip()
    username = str(config.get("grok2api_remote_username") or "admin").strip()
    password = str(config.get("grok2api_remote_password") or "").strip()
    if not base or not password:
        log("[!] grok2api credentials missing in config.json", logf)
        return False
    root = base.rstrip("/")
    for suffix in ("/api/admin/v1", "/api/admin", "/admin/api", "/admin"):
        if root.lower().endswith(suffix):
            root = root[: -len(suffix)].rstrip("/")
            break
    try:
        resp = std_requests.post(
            f"{root}/api/admin/v1/auth/login",
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            json={"username": username, "password": password},
            timeout=30,
            proxies={},
        )
        if resp.status_code >= 400:
            log(f"[!] grok2api login HTTP {resp.status_code}", logf)
            return False
        at = resp.json().get("data", {}).get("tokens", {}).get("accessToken", "")
        if not at:
            log("[!] grok2api login missing accessToken", logf)
            return False
        document = build_grok2api_import_document(seed)
        file_bytes = (json.dumps(document, ensure_ascii=False) + "\n").encode("utf-8")
        label = email.replace("@", "_").replace("/", "_")[:48]
        resp = std_requests.post(
            f"{root}/api/admin/v1/accounts/import",
            headers={"Authorization": f"Bearer {at}", "Accept": "text/event-stream, application/json"},
            files={"file": (f"build-{label}.json", file_bytes, "application/json")},
            timeout=120,
            proxies={},
        )
        if resp.status_code >= 400:
            log(f"[!] grok2api import HTTP {resp.status_code}: {resp.text[:200]}", logf)
            return False
        log(f"[+] grok2api Build import ok: {email}", logf)
        return True
    except Exception as exc:
        log(f"[!] grok2api import error: {exc}", logf)
        return False


def convert_one(email: str, sso: str, idx: int, total: int, logf: Path | None) -> bool:
    log(f"[{idx}/{total}] === {email} ===", logf)
    token = normalize_sso_token(sso)
    if not token:
        log(f"[!] {email}: empty SSO", logf)
        return False

    try:
        # Pin reg-proxy for both browser + OAuth HTTP
        from grok_register.proxyutil import set_runtime_proxy

        set_runtime_proxy(MIXED)
        config["proxy"] = MIXED
        config["local_build_device_flow"] = True
        reg.assign_thread_proxy(lambda m: log(m, logf), force_new=True)
    except Exception as exc:
        log(f"[proxy] assign: {exc}", logf)

    try:
        reg.start_browser(log_callback=lambda m: log(m, logf))
    except Exception as exc:
        log(f"[!] browser start failed: {exc}", logf)
        return False

    page = reg._get_page()
    if page is None:
        log(f"[!] no page for {email}", logf)
        try:
            reg.stop_browser()
        except Exception:
            pass
        return False

    try:
        ua = str(config.get("user_agent") or "").strip()
        proxies = reg.get_proxies()
        seed = convert_sso_to_build(
            token,
            email=email,
            user_agent=ua,
            proxies=proxies,
            page=page,
            mode="browser",
            log_callback=lambda m: log(f"[DF] {m}", logf),
        )
    except SSOBuildError as exc:
        log(f"[!] Device Flow failed: {exc}", logf)
        try:
            reg.stop_browser()
        except Exception:
            pass
        return False
    except Exception as exc:
        log(f"[!] Device Flow exception: {exc}", logf)
        traceback.print_exc()
        try:
            reg.stop_browser()
        except Exception:
            pass
        return False

    if not seed or not seed.get("access_token"):
        log(f"[!] empty seed for {email}", logf)
        try:
            reg.stop_browser()
        except Exception:
            pass
        return False

    if access_token_has_bot_flag(seed.get("access_token")):
        log(f"[!] bot_flag_source=1 skip: {email}", logf)
        try:
            reg.stop_browser()
        except Exception:
            pass
        return False

    try:
        path = save_build_auth(seed, str(BUILD_AUTH_DIR), email=email)
        log(f"[+] Build OAuth saved: {path}", logf)
    except Exception as exc:
        log(f"[!] save_build_auth: {exc}", logf)

    try:
        import_to_grok2api(seed, email, logf)
    except Exception as exc:
        log(f"[!] import: {exc}", logf)

    try:
        config["cpa_export_enabled"] = True
        if not config.get("cpa_auth_dir"):
            config["cpa_auth_dir"] = str(GUI_DIR / "cpa_auths")
        _export_cpa_and_sub_from_build_seed(seed, email=email, log_callback=lambda m: log(m, logf))
    except Exception as exc:
        log(f"[!] CPA export: {exc}", logf)

    try:
        reg.stop_browser()
    except Exception:
        pass
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="Upgrade mass web_only → Build")
    ap.add_argument(
        "--accounts",
        action="append",
        default=[],
        help="Accounts file (email----password----sso). Repeatable.",
    )
    ap.add_argument("--limit", type=int, default=0, help="Max accounts (0=all)")
    ap.add_argument("--offset", type=int, default=0, help="Skip first N candidates")
    ap.add_argument("--sleep", type=float, default=8.0, help="Seconds between accounts")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    load_config()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    logf = LOG_DIR / f"upgrade_web_{stamp}.log"

    paths = [Path(p) for p in args.accounts] if args.accounts else list(DEFAULT_ACCOUNTS)
    skip = existing_build_emails()
    accounts = read_accounts(paths, skip)
    if args.offset:
        accounts = accounts[args.offset :]
    if args.limit and args.limit > 0:
        accounts = accounts[: args.limit]

    log(
        f"candidates={len(accounts)} skip_existing_build={len(skip)} "
        f"paths={[str(p) for p in paths]} dry_run={args.dry_run}",
        logf,
    )
    if not accounts:
        log("nothing to upgrade", logf)
        return 0
    if args.dry_run:
        for i, a in enumerate(accounts[:50], 1):
            log(f"  [{i}] {a['email']}  src={a['source']}", logf)
        if len(accounts) > 50:
            log(f"  ... +{len(accounts) - 50} more", logf)
        return 0

    ok_n = 0
    fail_n = 0
    for i, acct in enumerate(accounts, 1):
        if convert_one(acct["email"], acct["sso"], i, len(accounts), logf):
            ok_n += 1
        else:
            fail_n += 1
        if i < len(accounts):
            time.sleep(max(float(args.sleep), 1.0))
    log(f"DONE ok={ok_n} fail={fail_n} log={logf}", logf)
    return 0 if fail_n == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
