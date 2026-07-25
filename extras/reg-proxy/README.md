# 注册机专用代理（与 Clash Verge 隔离）

本目录跑一个**独立 mihomo 进程**，只给 `grok-register` 用。

**不会**导入订阅到 Clash Verge，**不会**改你的系统代理 / TUN / 节点选择。

| 项目 | Clash Verge（你的日常代理） | 本实例（仅注册机） |
| :-- | :-- | :-- |
| 状态 | **不改动** | 按需启停 |
| HTTP/mixed | `127.0.0.1:7897` | `127.0.0.1:17987` |
| SOCKS5 | `127.0.0.1:7898` | `127.0.0.1:17988` |
| 控制 API | `127.0.0.1:9097` | `127.0.0.1:19097` |
| 系统代理 / TUN | 保持你的设置 | **不启用** |
| 订阅 | 你自己的 Profile | 飞鸟云 + 红杏云（本地合成） |
| 实测出口 | 保持原样（如 `154.201.x.x`） | 注册节点出口（如 `100.20.x.x`） |

## 命令

```powershell
# 1) 从已拉取的订阅生成配置（可选，改 subs 后重跑）
python ./scripts\build_reg_proxy_config.py

# 2) 启动独立内核（不碰 Clash Verge）
powershell -ExecutionPolicy Bypass -File ./reg-proxy\start.ps1

# 3) 列出 / 切换 / 扫描出口 IP
python ./reg-proxy\rotate.py list
python ./reg-proxy\rotate.py switch --check
python ./reg-proxy\rotate.py scan

# 4) 注册（配置里 proxy 指向 17987）
cd ./grok-register
uv run python -u register_cli.py --extra 3 --threads 1

# 5) 用完关掉独立实例（不会停 Clash Verge）
powershell -ExecutionPolicy Bypass -File ./reg-proxy\stop.ps1
```

## 安全边界

- `stop.ps1` 只杀命令行含 `reg-proxy` 的进程，或只释放 `17987/17988/19097`。
- 不修改 Clash Verge 配置、订阅、系统代理。
- 订阅 token 仅存在本地 `./subs\` 与合成配置中，勿提交 git。
