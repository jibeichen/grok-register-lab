# Grok Register Lab

**二次开发 / 实验性分叉** · 公开研究记录

> 本仓库是基于社区注册机项目的 **二创实验版**，用于记录「从单次注册 → 批量流水线 → Build Device Flow」过程中的问题、优化路线与实测数据。  
> **不是**上游官方发行版；请勿与上游混用配置、账号或密钥。

---

## 谱系与版本声明（必读）

| 层级 | 项目 | 说明 |
| :--- | :--- | :--- |
| **上游原版** | [AaronL725/grok-register](https://github.com/AaronL725/grok-register) | 社区主流注册机（GUI/CLI、邮箱联动、导入 grok2api/CPA 等） |
| **中间二次开发** | [Summpot/grok-register](https://github.com/Summpot/grok-register) / 同源 mint 系 | 包结构、CLI、Device Flow、DO egress 等 |
| **本仓库** | **Grok Register Lab（本 repo）** | 在 **Summpot/grok-register @ `455174b`（2026-07-23）** 附近工作树基础上的 **本地实验分叉**，叠加 mass 编排、多语言 CTA、代理策略与运维手册 |

**本公开快照基于：**

- 基线 commit 族：Summpot `455174b` 一带（本机曾落后 `origin/main` 5 个 commit，**未整仓合并**上游后续改动）
- 额外本地改动：多语言邮箱注册 CTA、Device Flow 出口绑定尝试、reg-proxy mass 编排、web_only 补 Build 脚本等
- **脱敏**：已移除 `config.json`、代理列表、账号/SSO、日志、API 密钥、真实域名

上游若已更新 Device Flow（例如强制 `page.request`、跳过 accounts 预检），请以 **Summpot/Aaron 最新 main** 为准；本仓库保留的是 **实验期现场版本 + 说明**，便于对照「为什么当时出不了稳定 Build」。

---

## 免责声明

- 仅供自动化流程研究、测试环境验证与个人学习。
- 请遵守目标站点服务条款、当地法律与第三方服务限制。
- 滥用、批量灰产、绕过风控等用途与本仓库无关，风险自负。
- 公开内容 **不含** 可用账号、Cookie、OAuth token、邮箱密钥或代理订阅。

---

## 本仓库包含什么

```text
grok_register/          # 注册核心包（CLI / 浏览器 / 邮箱 / Device Flow / grok2api）
register_cli.py         # CLI 入口
config.example.json     # 配置模板（无密钥）
tests/                  # 单元测试（含多语言 CTA 等）
extras/reg-proxy/       # 实验用：隔离代理 + mass 编排脚本（示例）
docs/PROJECT_REPORT.md  # 从零到批量的完整情况说明与数据
```

**不包含：** 真实 `config.json`、号池、代理节点、mass 日志、Docker 号池数据库。

---

## 快速开始（研究用）

```powershell
# Python 3.13 + uv 推荐
cd grok-register-lab
uv sync
copy config.example.json config.json
# 编辑 config.json：邮箱 API、proxy、可选 grok2api

uv run python -u register_cli.py --count 1 --threads 1
```

批量 / 隔离代理编排见 `extras/reg-proxy/MASS_RUNBOOK.md`（路径已改为相对示例）。

---

## 文档

| 文档 | 内容 |
| :--- | :--- |
| **[docs/PROJECT_REPORT.md](docs/PROJECT_REPORT.md)** | 从最初注册到当前状态的完整说明：优化路线、原因、结果、产出数据、最近 1 小时数据、Build 失败分析与推测 |
| `extras/reg-proxy/MASS_RUNBOOK.md` | 大批量运行手册（脱敏示例） |

---

## 与上游差异（摘要）

相对公开 README 中的 mint/Summpot 系，本实验分叉额外关注：

1. **多语言注册页**（西/德/法/波等「邮箱注册」CTA 匹配）
2. **隔离代理内核** 上的 mass 编排（每节点账号数、pace、冷却）
3. **Web → Build Device Flow** 稳定性（代理 TLS / 同源 HTTP / SSO 预检 403）
4. **web_only 二次升 Build** 脚本（历史 SSO 常 403，见报告）

---

## License

MIT（见 `LICENSE`）。上游与中间分叉各自保留其 License 与版权声明；本仓库在合规前提下二次分发 **脱敏代码与研究报告**。

## 致谢

- [AaronL725/grok-register](https://github.com/AaronL725/grok-register)
- [Summpot/grok-register](https://github.com/Summpot/grok-register) 及社区 mint 相关工作
- [chenyme/grok2api](https://github.com/chenyme/grok2api)（可选入池网关，**不在本仓库内**）
