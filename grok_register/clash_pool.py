#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Clash 节点轮换器 — 代理池 hook 替换。

在 grok-register 调用 assign_thread_proxy / next_pool_proxy 时，
不返回固定代理，而是通过 Clash API 切换当前活跃节点。
"""

import os
import random
import threading
import time
from typing import Optional

try:
    import requests as _requests
except ImportError:
    _requests = None

# Clash API 地址
CLASH_API = os.environ.get("CLASH_API", "http://127.0.0.1:9097")
CLASH_MIXED_PORT = int(os.environ.get("CLASH_MIXED_PORT", "7897"))

# 代理组名
PROXY_GROUP = os.environ.get("CLASH_PROXY_GROUP", "Proxy")

# 节点缓存
_cache: list[str] = []
_cache_ts: float = 0
_cache_ttl: float = 120  # 2 分钟过期
_cache_lock = threading.Lock()

# 当前选中的节点名
_current_node: str = ""
_next_node_lock = threading.Lock()


def _fetch_nodes() -> list[str]:
    """从 Clash API 拉取代理组中的全部节点名。"""
    global _cache, _cache_ts
    if not _requests:
        return []
    try:
        resp = _requests.get(
            f"{CLASH_API}/proxies/{PROXY_GROUP}",
            timeout=5,
        )
        if resp.status_code == 200:
            data = resp.json()
            nodes = data.get("all", [])
            _cache = nodes
            _cache_ts = time.time()
            return nodes
    except Exception:
        pass
    # fallback: return cached nodes
    return _cache


def _switch_node(node_name: str) -> bool:
    """通过 Clash API 切换到指定节点。"""
    if not _requests or not node_name:
        return False
    try:
        resp = _requests.put(
            f"{CLASH_API}/proxies/{PROXY_GROUP}",
            json={"name": node_name},
            timeout=5,
        )
        if resp.status_code in (200, 204):
            return True
    except Exception:
        pass
    return False


def next_clash_node() -> str:
    """轮换到下一个 Clash 节点，返回代理 URL 字符串。"""
    global _current_node

    nodes = _fetch_nodes()
    if not nodes:
        # 没有节点，回退到 Clash 当前选中的代理
        return f"http://127.0.0.1:{CLASH_MIXED_PORT}"

    # 过滤掉非节点项（分组名、特殊占位）
    proxy_nodes = [n for n in nodes if not n.startswith("♻️") and not n.startswith("🎯") and n not in ("DIRECT", "REJECT")]

    with _next_node_lock:
        # 选下一个（避免连续选同一个）
        if not proxy_nodes:
            return f"http://127.0.0.1:{CLASH_MIXED_PORT}"

        if _current_node in proxy_nodes:
            idx = proxy_nodes.index(_current_node)
            next_idx = (idx + 1) % len(proxy_nodes)
        else:
            next_idx = random.randint(0, len(proxy_nodes) - 1)

        _current_node = proxy_nodes[next_idx]

    # 切换
    _switch_node(_current_node)
    time.sleep(0.3)  # 等 Clash 切换完成

    return f"http://127.0.0.1:{CLASH_MIXED_PORT}"


# ── 替换 grok-register 的代理池逻辑 ──

# 保存原函数
_original_assign = None
_original_next_pool = None


def patch_proxy_pool():
    """将 grok-register 的代理池替换为 Clash 节点轮换版。"""
    try:
        from grok_register import proxyutil as _pu
        from grok_register import app as _app

        global _original_assign, _original_next_pool

        _original_assign = _app.assign_thread_proxy
        _original_next_pool = _pu.next_pool_proxy

        def _clash_assign(log_callback=None, force_new=False):
            proxy = next_clash_node()
            # 设入 runtime proxy
            _pu.set_runtime_proxy(proxy)
            if log_callback:
                from grok_register.proxyutil import proxy_log_label
                log_callback(f"[proxy] Clash node → {_current_node} ⊕ {proxy_log_label(proxy)}")
            return proxy

        def _clash_next_pool(mode="random"):
            return next_clash_node()

        _app.assign_thread_proxy = _clash_assign
        _pu.next_pool_proxy = _clash_next_pool

        return True
    except Exception as exc:
        print(f"[clash_pool] patch failed: {exc}")
        return False


def unpatch_proxy_pool():
    """还原原始代理池。"""
    try:
        from grok_register import proxyutil as _pu
        from grok_register import app as _app

        if _original_assign:
            _app.assign_thread_proxy = _original_assign
        if _original_next_pool:
            _pu.next_pool_proxy = _original_next_pool
    except Exception:
        pass
