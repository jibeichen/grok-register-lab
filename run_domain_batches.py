#!/usr/bin/env python3
"""串行域名批次注册：example-domain-a.test × 90 → example-domain-b.test × 100。

- 单线程、随机账号间隔 5–20s
- 自动入本地 grok2api Web 池
- 本批关闭 Device Flow（批量稳定性优先；与近期 GUI 成功路径一致）
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "config.json"
OUT = ROOT / "output"
LOG = OUT / f"batch_domains_{time.strftime('%Y%m%d_%H%M%S')}.log"

BATCHES = [
    {
        "domain": "example-domain-a.test",
        "extra": 90,
        "accounts_file": str(OUT / "batch_domain_a_90.txt"),
        "label": "phase1_domain_a_90",
    },
    {
        "domain": "example-domain-b.test",
        "extra": 100,
        "accounts_file": str(OUT / "batch_domain_b_100.txt"),
        "label": "phase2_domain_b_100",
    },
]


def log(msg: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def load_config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def save_config(cfg: dict) -> None:
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def patch_for_batch(domain: str) -> None:
    cfg = load_config()
    cfg["defaultDomains"] = domain
    cfg["email_provider"] = "cloudflare"
    cfg["cloudflare_mail_mode"] = "cloud-mail"
    cfg["email_local_part_style"] = "student"
    cfg["register_threads"] = 1
    cfg["register_pace_enabled"] = True
    cfg["register_pace_between_accounts_s"] = [5.0, 20.0]
    cfg["register_browser_background"] = True
    cfg["register_browser_background_mode"] = "headless"
    # 批量：Web 入池（稳定路径）；不做 Device Flow
    cfg["local_build_device_flow"] = False
    cfg["grok2api_auto_add_build"] = False
    cfg["grok2api_auto_add_remote"] = True
    cfg["grok2api_remote_base"] = cfg.get("grok2api_remote_base") or "http://127.0.0.1:8000"
    cfg["grok2api_remote_mode"] = "v3"
    cfg["proxy"] = cfg.get("proxy") or "http://127.0.0.1:7897"
    save_config(cfg)
    log(f"config patched domain={domain} pace=5-20s build_flow=off web_pool=on")


def count_lines(path: str) -> int:
    p = Path(path)
    if not p.is_file():
        return 0
    return sum(1 for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip())


def run_batch(batch: dict) -> int:
    domain = batch["domain"]
    extra = int(batch["extra"])
    accounts_file = batch["accounts_file"]
    label = batch["label"]
    patch_for_batch(domain)
    Path(accounts_file).parent.mkdir(parents=True, exist_ok=True)
    # 空文件起步，确保 --extra 就是本批新增数
    if not Path(accounts_file).exists():
        Path(accounts_file).write_text("", encoding="utf-8")

    before = count_lines(accounts_file)
    log(f"=== START {label} domain={domain} extra={extra} accounts_file={accounts_file} before={before} ===")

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
        accounts_file,
    ]
    log(f"cmd: {' '.join(cmd)}")
    with LOG.open("a", encoding="utf-8") as fh:
        proc = subprocess.run(
            cmd,
            cwd=str(ROOT),
            stdout=fh,
            stderr=subprocess.STDOUT,
            text=True,
        )
    after = count_lines(accounts_file)
    gained = after - before
    log(
        f"=== END {label} exit={proc.returncode} lines_before={before} "
        f"lines_after={after} gained={gained} target={extra} ==="
    )
    return int(proc.returncode or 0)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    log(f"batch orchestrator start log={LOG}")
    log(f"plan: example-domain-a.test x90 then example-domain-b.test x100 (total 190)")
    codes = []
    for batch in BATCHES:
        code = run_batch(batch)
        codes.append(code)
        if code != 0:
            log(f"WARNING: batch {batch['label']} exited {code}, continue next phase")
        # 批次间冷却
        time.sleep(15)
    log(f"all phases done exit_codes={codes} log={LOG}")
    # 汇总
    for batch in BATCHES:
        n = count_lines(batch["accounts_file"])
        log(f"summary {batch['label']}: accounts_file_lines={n} target={batch['extra']}")
    return 0 if all(c == 0 for c in codes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
