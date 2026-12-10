# Mihomo-RuleSets → Hiddify 规则集

把 [PuthsenTaylor/Mihomo-RuleSets](https://github.com/PuthsenTaylor/Mihomo-RuleSets) 的 52 份 Mihomo classical 分流规则（15,251 条）自动转换为 **sing-box / Hiddify 可用的规则集**（`.srs` 二进制 + `.json` 源码），发布模式参考 [justin-wg/single-box-rules](https://github.com/justin-wg/single-box-rules)。

GitHub Actions **每天自动**拉取上游最新规则、转换、编译、校验并发布到 `release` 分支；在 Hiddify 里导入一次，之后客户端会按自己的周期自动刷新，**无需再手动更新**。

## 使用前提：发布到你自己的 GitHub

Hiddify 的 URLset 需要一个可访问的下载链接，所以需要把本仓库推送到你自己的 GitHub（公开仓库），让 Actions 每天自动生成：

```bash
# 在本目录内执行（先在 GitHub 上建好空仓库）
git init && git add . && git commit -m "init"
git branch -M main
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git push -u origin main
```

推送后到仓库 **Actions** 页启用工作流（首次自动运行，约 1 分钟生成 `release` 分支）。然后把本文及 `import/*.json`、`import/hiddify.html` 里的 `ShiLeiken/mihomo-hiddify-rulesets` 全部替换成 `<你的用户名>/<仓库名>`（本地已生成的成品文件里同样带此占位符；Actions 之后生成的版本会自动填好真实地址）。

## 导入 Hiddify（推荐）

### 方式一：导入助手

用浏览器打开 `import/hiddify.html`（离线可用），勾选需要的规则组、选择 Raw / jsDelivr 来源，点「复制规则 JSON」，然后在 Hiddify **设置 → 路由 → ⚮⋮** 菜单选「**从剪贴板导入规则**」；或「下载 JSON」后用「**从文件导入规则**」。

### 方式二：固定预设

直接在上述菜单选「从剪贴板/文件导入规则」，内容取自：

| 来源 | 导入包 |
|---|---|
| GitHub Raw | `https://raw.githubusercontent.com/ShiLeiken/mihomo-hiddify-rulesets/release/import/hiddify-raw.json` |
| jsDelivr | `https://cdn.jsdelivr.net/gh/ShiLeiken/mihomo-hiddify-rulesets@release/import/hiddify-cdn.json` |

预设含 14 个默认启用的分组（次序照上游「手动接入」要求），另含 8 个默认关闭的独立集（YouTube / Gemini / YouTube Music / Instagram / WhatsApp / Muse / Grok / Copilot，需单独出口时才启用，且已排在父集之前）。**导入会替换现有自定义路由列表（保留节点订阅）**，如需备份请先在同一菜单「保存规则到文件」。

### 方式三：单独添加规则

**设置 → 路由 → ＋**，选择匹配后的出站（代理 / 直连 / 拦截），在 **URLset** 粘贴下表的 SRS 链接，再按需调整顺序（Hiddify 自上而下匹配）。

## 规则下载地址

`release` 分支每天随上游更新；jsDelivr 有缓存，可能稍晚刷新。

| 分组 | 出站 | SRS · GitHub Raw | SRS · jsDelivr |
|---|---|---|---|
| 局域网 · `mihomo-lan`（domain + ip） | direct | `https://raw.githubusercontent.com/ShiLeiken/mihomo-hiddify-rulesets/release/srs/lan-domain.srs` …`/lan-ip.srs` | `https://cdn.jsdelivr.net/gh/ShiLeiken/mihomo-hiddify-rulesets@release/srs/lan-domain.srs` … |
| Spotify · `mihomo-spotify`（process + domain + ip） | proxy | `…/srs/spotify-process.srs` 等 | 同上 |
| Google · `mihomo-google` | proxy | `…/srs/google-process.srs` 等 | 同上 |
| Apple · `mihomo-apple` | proxy | `…/srs/apple-process.srs` 等 | 同上 |
| Netflix · `mihomo-netflix` | proxy | `…/srs/netflix-process.srs` 等 | 同上 |
| Disney · `mihomo-disney`（无 ip） | proxy | `…/srs/disney-process.srs` 等 | 同上 |
| Emby · `mihomo-emby`（无 ip） | proxy | `…/srs/emby-process.srs` 等 | 同上 |
| TikTok · `mihomo-tiktok`（无 ip） | proxy | `…/srs/tiktok-process.srs` 等 | 同上 |
| Telegram · `mihomo-telegram` | proxy | `…/srs/telegram-process.srs` 等 | 同上 |
| Meta · `mihomo-meta` | proxy | `…/srs/meta-process.srs` 等 | 同上 |
| Twitter · `mihomo-twitter` | proxy | `…/srs/twitter-process.srs` 等 | 同上 |
| AI · `mihomo-ai` | proxy | `…/srs/ai-process.srs` 等 | 同上 |
| 国内直连 · `mihomo-domestic-direct` | direct | `…/srs/domestic-direct-process.srs` 等 | 同上 |
| Github · `mihomo-github`（无 ip） | proxy | `…/srs/github-process.srs` 等 | 同上 |

完整文件名清单：每组按 `_process` / `_domain` / `_ip` 三类拆分（不存在的类别不建文件），命名如 `mihomo-google-domain.srs`；同名 `.json` 源码在 `json/` 目录。独立集文件名为 `youtube-*`、`gemini-*`、`ytmusic-*`、`instagram-*`、`whatsapp-*`、`muse-*`、`grok-*`、`copilot-*`。

## 原生 sing-box 配置

把 `import/sing-box-raw.json`（或 jsDelivr 版）里的 `route.rule_set` 与 `route.rules` 合并进现有配置，放在兜底规则之前；出站标签默认 `proxy` / `direct`，请按实际配置调整。适用于 sing-box 1.11+（支持规则动作）。

## 转换规则映射

| Mihomo classical 条目 | sing-box rule-set 字段 | 说明 |
|---|---|---|
| `DOMAIN,x` | `domain` | 精确域名 |
| `DOMAIN-SUFFIX,x` | `domain_suffix` | 含裸域与子域 |
| `DOMAIN-KEYWORD,x` | `domain_keyword` | 关键词 |
| `IP-CIDR,x` / IPv6 | `ip_cidr` | 归一化 CIDR |
| `PROCESS-NAME,x` | `process_name` + `package_name` | 双写：桌面进程名与 Android 包名各自匹配 |
| `AND,((PROCESS-NAME,a),(DOMAIN-SUFFIX,b))` | `type: logical, mode: and` | 保持与语义 |

- 条目按文件合并进同一 headless 规则（同文件条目本来同落一个策略，OR 语义不变）；进程字段与域名字段不混在同一条规则里（sing-box 中二者是 AND 关系）。
- 转换时逐文件核对头注条数与实际解析条数，不一致即报错中止；SRS 每份编译后都反编译回读校验。
- 已知语义差异：Mihomo 的 IP 集会先把域名解析成 IP 再比对；sing-box 只对已知目的 IP 匹配 `ip_cidr`，域名流量想命中 IP 集需配合 fake-ip / 预解析（Hiddify 默认 DNS 策略下大部分场景可用）。
- 进程规则：`process_name` 仅桌面端生效，`package_name` 仅 Android 生效，其他平台静默不命中。上游的 IP-ASN 直达行（字节 / Telegram / Meta / 腾讯 ASN）不入规则集，sing-box 无 ASN 匹配字段，如需兜底可在 Hiddify 内置地区规则或 GEOIP 上补充。

## 自动更新机制

- 每天北京时间 **08:23**（上游每日 08:00 巡检之后）由 GitHub Actions 拉取上游 `main` 快照重新生成，也支持 Actions 页手动触发（workflow_dispatch）。
- 工作流先跑单测，再转换，然后用 **sing-box 1.11.15**（校验 sha256）编译全部 `.srs` 并逐份反编译验证，最后发布到 `release` 分支；任一步失败则不发布，客户端继续使用上一版。
- 发布提交注明所用上游 commit，规则随上游每日巡检同步。

## 目录结构

```
├── .github/workflows/update.yml   # 每日自动转换 + 发布
├── scripts/convert.py             # Mihomo classical → sing-box rule-set 转换器
├── scripts/test_convert.py        # 转换器单元测试
├── import/                        # Actions 生成的导入包（本地预览版含 ShiLeiken/mihomo-hiddify-rulesets 占位符）
└── output/                        # 本地预生成成品：json/（源码）、srs/（二进制）、import/（导入包）
```

## 来源与许可

规则内容全部来自 [PuthsenTaylor/Mihomo-RuleSets](https://github.com/PuthsenTaylor/Mihomo-RuleSets)（CC BY-SA 4.0，八位公开作者清单合并审计而成，上游致谢名单见其 README），本仓库仅做格式转换，不增删条目；转换脚本采用 MIT。再分发转换后的规则集请同样遵守 CC BY-SA 4.0 并保留出处说明。
