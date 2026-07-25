# 大批量注册运行手册（双域名 × 1000）

## 目标

- `example-domain-a.test`：1000
- `example-domain-b.test`：1000
- 两域名轮流，每域名每次 50
- 出口轮换：隔离 reg-proxy 节点，**每 1 个账号切一次**（降 IdP 限流）
- **不改动 Clash Verge（7897）**

## 当前策略

| 层 | 行为 |
| :-- | :-- |
| 注册浏览器代理 | **仅** `http://127.0.0.1:17987`（reg-proxy） |
| reg-proxy 节点 | `working_unique_nodes.txt`（A+B 池，**每节点 1 号**） |
| 节点策略 | 见 `node_pool_policy.json`；C 级（法/瑞典/英/美02）剔除 |
| 账号间隔 | 5–10s；节点切换后冷却 3s；device-code mint 最小间隔 5s |
| Device Flow HTTP | 优先浏览器同源出口（Playwright APIRequest），失败再 socks5h curl |
| 免费公开代理 | **已取消** — 不扫描、不入池 |
| 入池 | Build Device Flow + grok2api auto import 开启 |
| web_only 补 Build | `upgrade_web_only_to_build.py`（见下） |

## 命令

```powershell
# 确保隔离内核
powershell -ExecutionPolicy Bypass -File ./reg-proxy\start.ps1

# 启动（可断点续跑 mass_state.json）
python -u ./reg-proxy\mass_register.py

# 看进度
Get-Content ./reg-proxy\mass_state.json
Get-Content ./reg-proxy\mass-logs\console_*.out.log -Tail 40

# 已有 web_only 二次 Device Flow 补 Build（先 dry-run；必须用 grok-register venv）
cd ./grok-register
.\.venv\Scripts\python.exe -u ./reg-proxy\upgrade_web_only_to_build.py --limit 5 --dry-run
.\.venv\Scripts\python.exe -u ./reg-proxy\upgrade_web_only_to_build.py --limit 20
```

## 状态文件

- `./reg-proxy\mass_state.json` — 各域名完成数 / 累计 stats
- `./grok-register\output\mass_domain_a.txt`
- `./grok-register\output\mass_domain_b.txt`

## 停止

```powershell
Get-CimInstance Win32_Process |
  Where-Object { $_.CommandLine -match 'mass_register\.py|register_cli\.py' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
```

## 粗算耗时

- 约 1.5–2.5 分钟 / 账号（含 Device Flow，fast pace）
- 2000 账号 ≈ 50–80 小时（单线程）
