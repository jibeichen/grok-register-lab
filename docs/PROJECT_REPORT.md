# Grok 注册流水线实验报告（脱敏公开版）

> 报告日期：2026-07-26  
> 对应代码：本仓库（**Grok Register Lab**）  
> 基线声明：二次开发自社区注册机谱系，工作树对齐 **Summpot/grok-register ≈ `455174b`（2026-07-23）** 一带，**未**合并其后 `origin/main` 的 5 个 commit（含强制 `page.request` 等）。  
> 数据为单机实验环境实测，**已脱敏**（无域名、无密钥、无账号明文）。

---

## 1. 项目是什么、从哪来

### 1.1 产品目标

在可控代理出口下，自动化完成：

1. 邮箱注册 Grok（Web SSO）  
2. （可选）Web SSO → **Grok Build OAuth**（Device Flow）  
3. （可选）导入本地 **grok2api** 号池，供 API / 客户端使用  

### 1.2 谱系（二创声明）

| 层级 | 仓库 / 角色 | 本实验的关系 |
| :--- | :--- | :--- |
| 上游原版 | [AaronL725/grok-register](https://github.com/AaronL725/grok-register) | 社区主流注册机；GUI/CLI、邮箱、导入生态 |
| 中间二次开发 | [Summpot/grok-register](https://github.com/Summpot/grok-register) 等 mint 系 | 包化 CLI、Device Flow、egress 等 |
| **本仓库** | **Grok Register Lab** | 在中间二次开发某版本上的 **实验分叉 + 运维编排 + 问题复盘** |

**明确：这是二创 / 实验记录，不是 Aaron 或 Summpot 官方发行版。**

### 1.3 实验环境（脱敏）

| 项 | 说明 |
| :--- | :--- |
| OS | Windows |
| 注册浏览器 | Camoufox（反检测 Firefox + Playwright API） |
| 邮箱 | Cloudflare Email Routing + Cloud Mail 类 Worker（自有域名，**域名已脱敏**） |
| 代理 | 独立 mihomo/reg-proxy 出口（与日常 Clash 端口隔离） |
| 入池 | 本地 grok2api（Docker，可选） |
| 并发 | 单线程注册（`--threads 1`），靠换节点扩出口 |

---

## 2. 从「能注册」到「现在」的时间线

| 阶段 | 目标 | 结果（摘要） |
| :--- | :--- | :--- |
| A. 邮箱链路 | 域名收信、学生风格本地部分 | 收信可用；需先创建 CF 地址 |
| B. 单次 Web 注册 | 验证码 + Turnstile + SSO | Web 注册可稳定拿到 SSO |
| C. 入 grok2api Web | 自动 import | Web 池可写入 |
| D. Web→Build Device Flow | mint device_code → 浏览器 Continue/Allow → poll token | **部分成功**；失败则 `web_only` |
| E. 批量 mass | 双域名目标各 1000、节点轮换 | 可长时间跑；Build 率不稳 |
| F. 多语言 CTA | 西/德/法等「邮箱注册」按钮匹配 | 漏匹配 error 明显下降 |
| G. 出口与限流 | 1 账号/节点、放慢 pace、mint 间隔 | 降 Access denied 压力 |
| H. 对照上游 GitHub | Summpot 已强制 page.request、跳过 SSO HTTP 预检 | 解释本地 TLS/403 现象；**本公开快照未整仓合并** |

---

## 3. 优化路线（做了什么 → 为什么 → 结果）

### 3.1 路线总览

```text
注册成功率
    │
    ├─ 邮箱 / Turnstile / 表单 ──────────► 偏「有没有 Web」
    │
    └─ Device Flow（Web→Build）──────────► 偏「有没有 Build token」
           │
           ├─ 代理 TLS / 同源 HTTP
           ├─ 打开 verify 页导航
           ├─ IdP 限流（Access denied）
           └─ SSO 预检 403（二次升级）
```

### 3.2 优化项明细

| # | 优化 | 原因 | 做法 | 结果 |
| :---: | :--- | :--- | :--- | :--- |
| 1 | **Consent Allow 用 form.submit** | 按钮点击易 Invalid action | 浏览器内 form 提交 | Allow→done 路径可用，Build 成为可能 |
| 2 | **隔离 reg-proxy 出口** | 日常 Clash 与注册互相污染 | 独立 mixed 端口，不改日常代理 | 出口可控、可轮换节点 |
| 3 | **mass 编排** | 手工换节点不可持续 | `mass_register.py`：域名分片、节点轮换、state 续跑 | 可跑到累计数百账号 |
| 4 | **多语言邮箱 CTA** | 西/德/法页 `has_email_cta=False` 误失败 | 扩展 labels + JS 模式 + 单测 | 近日志「找不到邮箱注册」≈ 0 |
| 5 | **降单节点连号** | 同出口连续 mint → Access denied | 1 账号/节点、pace 5–10s、mint gap 5s | 限流类失败减少（未消灭） |
| 6 | **Device Flow HTTP 同源尝试** | curl 走代理 TLS 失败，浏览器却正常 | 优先 Playwright APIRequest，curl 回退 | 方向与上游一致；公开快照时效果未跑满长窗 |
| 7 | **web_only 二次升级脚本** | 历史 Web 想补 Build | 独立脚本读 accounts 再 Device Flow | **大量 `validate SSO HTTP 403`**，存量难救 |
| 8 | **对照上游 commit** | 避免闭门造车 | 发现上游已强制 page.request、跳过预检 | 合理化解释 TLS/403；建议后续对齐而非盲 pull |

**刻意未做：**「同号 Device Flow 失败立刻换节点重试」——避免复杂状态机与风控放大（实验选择）。

---

## 4. 产出数据（累计，停机快照）

> 来源：`mass_state.json` 类状态（脱敏数字，无账号）。  
> 统计口径：`build_clean` = 注册 + 干净 Build token；`web_only` = 有 Web/SSO、无干净 Build；`error` = 注册阶段失败。

| 指标 | 数值 | 备注 |
| :--- | ---: | :--- |
| 域名 A 完成行数 | **149** | 目标曾设 1000 |
| 域名 B 完成行数 | **123** | 目标曾设 1000 |
| **build_clean（累计）** | **194** | 可进 Build 池的主产出 |
| **web_only（累计）** | **77** | 半成功：Web 有、Build 无 |
| **error（累计）** | **87** | 验证码超时、页失败等 |
| build_bot | **0** | bot_flag 拒绝路径几乎未触发 |
| rounds | **148** | mass 轮次计数 |

**粗算有效注册（clean+web）≈ 271**  
**其中 Build 成功率（clean / (clean+web)）≈ 194/271 ≈ 71.6%**  
**web_only 占比 ≈ 28.4%**（这是「看起来 Build 变少」的主因之一）

### 4.1 近 30 个 run 日志信号（抽样）

| 信号 | 约计数 | 含义 |
| :--- | ---: | :--- |
| `+ build_clean` | 32 | 升 Build 成功 |
| `+ web_only` | 23 | 升 Build 失败 |
| `本地 Device Flow 失败` | 23 | 与 web_only 同量级 |
| `OAuth TLS via proxy failed` | 8 | mint/poll 代理 TLS |
| `browser open verify failed` | 8 | 打开 device 页失败 |
| `Access denied` | 2 | IdP 拒 token |
| 邮箱 CTA 未找到 | 0 | 多语言修复后 |

---

## 5. 最近约 1 小时产出与现象

> 窗口：停机前约 1 小时内 `run_*.log`（约 11 个 run 文件）。  
> 时间约 **00:49–01:23（本地时区，2026-07-26）**，含重启 mass（改为 1 账号/节点）前后。

| 指标 | 约 1 小时内 |
| :--- | ---: |
| 日志 run 数 | **11** |
| **build_clean** | **7** |
| **web_only** | **10** |
| Device Flow 失败标记 | **10** |
| OAuth TLS via proxy | **2** |
| browser open verify failed | **2** |
| Access denied | **1** |

**解读：**

- 这一小时 **Build 产出低于 Web 半成功**：7 clean vs 10 web_only → 升 Build 成功率仅约 **7/17 ≈ 41%**（仅成功注册子集）。  
- 与全量累计 ~72% Build 率相比，**短期窗口更差**，说明问题在 **Device Flow 稳定性波动**，而不是「完全不能注册」。  
- 同窗仍能出 7 个 clean，证明 **OAuth 合同 / client_id / Allow 主路径未死**。

---

## 6. 为什么「不能稳定产出 Build 账号」

### 6.1 机制（不是猜测）

流水线分类：

```text
注册拿到 SSO
  → Device Flow 成功 → build_clean（通常只入 Build，跳过 Web 导入）
  → Device Flow 失败 → web_only（有 Web，无干净 Build token）
  → 注册阶段失败     → error
```

因此用户体感「Build 变少 / 出不了 Build」，在数据上首先是：

> **Web 注册成功了，但 Web→Build 的 Device Flow 失败了。**

### 6.2 已观测到的失败断点（有日志证据）

| 断点 | 证据 | 作用位置 |
| :--- | :--- | :--- |
| **OAuth HTTP 经代理 TLS 失败** | `xAI OAuth TLS via proxy failed` | device/code 或 token 的 Python HTTP |
| **打开 verify 页失败** | `browser open verify failed: Page.goto...` | 浏览器打开 user-code 页 |
| **IdP 限流** | `Access denied` / slow_down | mint 或 poll |
| **Consent 偶发 error page** | Allow 后 Retry | 多数可恢复，少数仍失败 |
| **二次升级 SSO 预检 403** | `validate SSO failed HTTP 403` | 历史账号补 Build（与新注册不同） |

### 6.3 合理化推测（有证据支撑的推断）

下列为 **推测**，按可信度排序：

1. **高可信：Device Flow 的 HTTP 与浏览器 UI 出口/TLS 栈不一致**  
   - 浏览器 Continue/Allow 常成功（`form_submit` 大量出现）。  
   - 同时 Python `curl_cffi`/requests 经 SOCKS/HTTP 代理出现 TLS EOF / max retries。  
   - **推测**：同一「逻辑代理」下，浏览器栈与 curl 栈握手路径不同，导致「半成功 → web_only」。  
   - 上游 Summpot `40df83a` 直接改为 **强制 `page.request`、去掉 curl 旁路**，与该推测同向。

2. **高可信：对 `accounts.x.ai` 的 HTTP 预检易 403，不能当「SSO 已死」的充分条件**  
   - 二次升级脚本连续 403。  
   - 上游 `2afb4b1` 写明 page.request 预检常 403（WAF），grok-build 也不预检。  
   - **推测**：存量 web_only 里有一部分 SSO 仍可用，被预检误杀；也有一部分确实过期。

3. **中可信：出口质量与导航超时**  
   - `browser open verify failed` 与 TLS 失败同量级。  
   - **推测**：部分节点延迟/丢包导致 goto 超时，与账号本身无关。

4. **中可信：同出口短时间多次 device mint 触发 IdP 风控**  
   - 有 Access denied；降频后仍偶发。  
   - **推测**：阈值是放大器，不是唯一根因。

5. **低可信（已基本排除）：多语言按钮导致「完全不能注册」**  
   - 修复后 CTA miss ≈ 0；且 web_only 说明注册已完成。

6. **低可信：grok2api 或 client_id 配错导致「永远无 Build」**  
   - 累计 194 clean 已入库路径跑通，不支持「配置全错」。

### 6.4 一句话

**问题点主要在「注册成功之后的 Device Flow 升 Build」层：代理上的 OAuth HTTP / 打开授权页不稳定 + 少量 IdP 限流；不是邮箱注册主流程整体报废。**

---

## 7. 与上游 GitHub 信息的对齐（2026-07-26 查阅）

Summpot/grok-register 在本地基线之后至少有：

| Commit 主题 | 对实验的含义 |
| :--- | :--- |
| Device Flow 用 Playwright `page.request` | 从根上消掉 curl+proxy TLS 分叉 |
| 跳过 accounts HTTP 预检 | 解释 403 预检 |
| sign-up switch | 登录页切注册 |
| cooperative cancel | 进程控制 |

AaronL725 近几日更多是 **Cloud Mail 验证码 / cookie 文案**；open issue 有第三方邮箱被拒（风控），与 Device Flow TLS 不是同一类问题。

---

## 8. 建议的后续路线（公开建议，非承诺）

1. **对齐上游 Device Flow**：强制浏览器 `page.request` 绑定，去掉或严格降级 curl 旁路。  
2. **取消 mint 前 accounts 预检**；坏 SSO 在 verify bounce 时再失败。  
3. **按节点统计** web_only 率，淘汰高失败出口。  
4. **存量 web_only**：优先「新鲜 SSO」；过期号需重新登录，而不是盲跑预检。  
5. **合并上游时用 cherry-pick / 三方 diff**，保留 mass 编排与多语言 CTA。

---

## 9. 数据与隐私

- 本报告数字来自实验状态文件与 run 日志聚合。  
- 已去除：真实域名、邮箱、SSO、Build token、代理订阅、管理密码、client key。  
- 复现实验请使用自有邮箱域名与合法代理，并遵守服务条款。

---

## 10. 附录：指标定义

| 字段 | 定义 |
| :--- | :--- |
| `build_clean` | 注册成功且获得未 bot 标记的 Build access_token |
| `web_only` | 注册成功（有 SSO/账号行）但无干净 Build token |
| `error` | 未完成注册（验证码、CTA、超时等） |
| `build_bot` | Build token 带 bot_flag，默认不入池 |

---

*本文件随 Grok Register Lab 公开快照一并发布，用于技术复盘与社区对照。*
