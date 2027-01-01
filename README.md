# Route Library · 应用分流库

国内应用优先直连，海外服务独立选择出口。同一份分类生成 Surge、Reka、Egern、Mihomo 原生规则。只提供规则和配置片段。

[规则目录](https://github.com/xfoxtbat/route-library/blob/release/CATALOG.md) · [Surge 简版](https://github.com/xfoxtbat/route-library/blob/release/examples/surge-simple.conf) · [Surge 分组版](https://github.com/xfoxtbat/route-library/blob/release/examples/surge.conf) · [Mihomo](https://github.com/xfoxtbat/route-library/blob/release/examples/mihomo.yaml) · [同步记录](https://github.com/xfoxtbat/route-library/actions/workflows/sync.yml) · [来源和哈希](https://github.com/xfoxtbat/route-library/blob/release/sources.lock.json)

## 使用

1. 在配置副本中保留设备管理、回家线路和精确例外。先检查前置模块以及临时规则。Surge 简版只要求已有 `Proxy` 组。分组版按目录把策略占位名替换成自己的组名。配置只保留一个 `[Rule]` 和一条末尾 `FINAL`。
2. 按需取用单个规则。以下片段依赖已有的 `AI`、`Video` 和 `Proxy` 组。完整顺序见分组版。

```ini
RULE-SET,https://raw.githubusercontent.com/xfoxtbat/route-library/release/surge/WeChat.list,DIRECT
RULE-SET,https://raw.githubusercontent.com/xfoxtbat/route-library/release/surge/ChinaAI.list,DIRECT
RULE-SET,https://raw.githubusercontent.com/xfoxtbat/route-library/release/surge/Gemini.list,AI
RULE-SET,https://raw.githubusercontent.com/xfoxtbat/route-library/release/surge/YouTube.list,Video
RULE-SET,https://raw.githubusercontent.com/xfoxtbat/route-library/release/surge/Google.list,Proxy
```

3. Mihomo 示例用 JSON 兼容 YAML 表示。合并 `rule-providers` 和 `rules`，替换策略名并提供 GeoIP 数据库。不要直接粘贴到 Stash、Reka 或 sing-box。订阅固定版本时，把各 URL 中的 `release` 换成[发布历史](https://github.com/xfoxtbat/route-library/commits/release/)里同一提交的完整 SHA。需要回退时换回上一个通过验证的 SHA，刷新外部资源并验证命中。

## 原生订阅

同一分组 ID 在各目录保持一致。下表使用 `AppleAI` 示范，完整文件路径、摘要、类型和数量见 [manifest](https://github.com/xfoxtbat/route-library/blob/release/manifest.json)。先确认所选提交包含该目录。订阅基础地址为 `https://raw.githubusercontent.com/xfoxtbat/route-library/<完整发布提交或 release>/`。跨表迁移应先固定同一版本，逐表加载失败时保留原配置。

| 客户端 | 相对路径 | 引用要求 |
|---|---|---|
| Surge | `surge/AppleAI.list` | RULE-SET |
| [Reka](https://getreka.com/zh/docs/config/rules) | `reka/AppleAI.yaml` | `behavior: classical` 与 `format: yaml`，DNS 仅使用域名表 |
| [Egern](https://egernapp.com/zh-CN/docs/configuration/rules/) | `egern/rules/AppleAI.yaml` | `rule_set`，根级集合 |
| [Egern DNS](https://egernapp.com/zh-CN/docs/configuration/dns/) | `egern/dns/AppleAI.list` | `proxy_rule_set`，需在客户端核实实际导入和解析 |
| Mihomo | `mihomo/AppleAI.yaml` 或 `mihomo/classical/AppleAI.yaml` | classical。纯域名和纯地址另见 `domain/`、`ipcidr/` |

`TelegramIP` 不参与 DNS。Surge、Mihomo 和 Reka 在引用处加 `no-resolve`。Egern 已写入 `no_resolve`。请按客户端能力分别配置 DNS、真实地址例外、系统代理绕过。匹配 `AppleLocal` 先于 `AppleAI`，后者先于 `Apple`。检查前置模块是否已接管同一业务。

[AppleFlow Core](https://github.com/Kianuni/AppleFlow) 的 Siri 与 PCC 分别合入 AppleLocal 和 AppleAI。三条既有 iCloud mask 后缀保留子域覆盖，其他条件按上游精确或后缀匹配。完整例外和差异见 `audit/appleflow.json`。不引入 Full、特殊地区版本或独立 APNs 整包。规则不会自动设置真实 IP 或系统代理绕过。

## 匹配依据

- 专项例外先于通用规则。微信、国内 AI、国内媒体和常用应用直连。Apple 分开处理下载、Siri、推送、测试分发、智能、视频和常规服务。`gspe1-ssl.ls.apple.com` 也影响区域判断，`mask` 涉及专用代理。若不需要这些策略，先调整 AppleAI。不要把整个 `akadns.net` 指向 APNs。
- Gemini、Lens 和 YouTube 先于 Google。Copilot 先于 GitHub 与微软。`microsoft.com` 默认直连，OneDrive 和 `microsoftonline.com` 单列。支付、验证码、遥测和共享存储不应仅因 AI 服务也调用它们而被整体归为 AI。PayPal、Wise 均留独立选项，使用时注意账号地区和稳定性。
- `China` 在 `Global` 前，完全相同的规则从后者删除。特定海外服务可以更早命中。共享 CDN 的裸后缀有部分被剔除。更具体的子域仍可能匹配。Telegram IP 集合用于已有 IP 的连接。Surge 末尾 `GEOIP,CN,DIRECT` 允许必要解析，失败由 `FINAL,Proxy,dns-failed` 接管。未知域名解析到中国 IP 可能直连，国内 App 的海外 SDK 也可能走代理。
- 一条连接一般仅能按目标分类。无法仅凭域名保证整个 App 的全部连接都走同一出口。本库不修改 DNS、去广告、UDP 或证书设置。参考 [Surge 匹配顺序](https://manual.nssurge.com/rules/overview.md)、[规则集](https://manual.nssurge.com/rules/ruleset.md) 及 [Mihomo](https://wiki.metacubex.one/config/rule-providers/)。

## 维护

`main` 维护源码，[release](https://github.com/xfoxtbat/route-library/tree/release) 保存可订阅结果和对应源码。每天 UTC 23:27 和手动检查候选。按仓库固定提交下载、记录 SHA-256，检查空集、类型、前版数量、基础大表变动及首条命中。成功且有实质内容变化才生成待批准凭据。三个工作流均无仓库写权限。GitHub 定时调度可能延后，长期无活动也可能暂停。回归用例无法保证上游所有新增域名都正确。

使用干净的源码副本，把完整发布快照放在 `previous/`，以同一工作目录依次执行以下命令。失败后重新从第一步执行。不要把现行发布目录当成构建目录。

```sh
python3 build.py
python3 verify.py
python3 review.py
python3 build.py --match gemini.google.com www.youtube.com
```

使用 Python 3.11 或更新版本及 PyYAML 6.0.2，可运行 `python3 -m unittest -q test_native test_gate`。另将已审 `sources.lock.json` 复制到源码副本，第一步用 `python3 build.py --locked` 可按锁定版本重建，依赖上游仍提供对应对象。`--match` 离线列出域名命中的所有组，首项优先，不模拟 DNS、IP、模块或客户端状态。调整分类改 `policy.py`，同时改 `cases.txt`。`!` 开头的测试禁止指定分类命中。

[统计](https://github.com/xfoxtbat/route-library/blob/release/report.json) 中总量按组相加，组间可重叠。[命中细节](https://github.com/xfoxtbat/route-library/blob/release/audit/matches.json) 与[两张大表的交集](https://github.com/xfoxtbat/route-library/blob/release/audit/overlap.json) 可追溯首选。[交叉检查](https://github.com/xfoxtbat/route-library/blob/release/audit/comparison.json) 仅用第三方列表中带点的精确域名或后缀本身作为样本。`direct` 代表明确直连，`policy` 代表交给策略组，`geo-or-final` 代表仍需 IP 判断或兜底。域名数不代表请求比例。

## 优先规则与升级

从 `b22226c` 升级时，请按新版示例补入下列两张表。手动运行 Inspect candidate 时勾选 `locked` 可沿用上次发布的上游版本，只更新分类逻辑。定时构建继续获取最新上游。旧配置若只更新原有列表，无法获得两个新增的优先表。`GoogleCN` 和 `ChinaApps` 自身也有增量，跟踪动态版本的订阅者需检查其顺序。

- `GooglePriority` 放在 `GoogleCN` 之前，和 `Google` 共用 Search，精确处理 Scholar。`GoogleCN` 增加精确的 `services.googleapis.cn`。
- `MicrosoftPriority` 放在 `MicrosoftLocal` 之前、Copilot 和 OneDrive 之后，和 Microsoft 共用 Office。Teams、cloud.microsoft 用后缀，Graph 用精确匹配。登录基线不变。
- `ChinaApps` 补上海迪士尼、国服英雄联盟及 LPL 后缀。若采用自有组名，按 `mapping.json` 和 `examples` 的顺序对应。客户端模块及已有精确例外优先核查。

`NONE` 要求所有域名表无命中。`python3 review.py` 使用 `previous/` 的既有发布副本比较首项，生成 `audit/first-changes.json` 和 `audit/mixed.json`。`*.` 在此表示去掉精确匹配后的默认子域行为，更具体的子域仍可覆盖。`derived` 单列继承的子域边界。旧 `reviewed.json` 与 `coverage.json` 仅用于历史对照。新增单标签后缀和网段变化须独立修订策略。

`anchors.json` 固定首次完整发布清单摘要、对照数量、三份来源的两套已核对记录和其他选中输入的正则摘要。每次构建均校验规则类型、内容和重复次数，忽略顺序、空行和整行注释。三份来源中普通记录调整也会被拦，请审阅实际输入后单独调整锚点。不得通过把当前数量自动认作新锚点处理缩量。`snapshot.json` 保存后续正式快照的完整文件摘要。审查、报告等差异文件不是单独交付的理由。

## 审核和交付

PR 同时检查已发布的来源锁与最新来源。首次锁定重建仅为已知旧版补入 `appleflow.py` 中固定的输入。按 `audit/delta.json` 为各表增删、首项变化、派生子域、顺序和目标变动逐项编号。技术审查按相同原因分批，记录范围、依据、反例和测试。`decisions.json` 绑定前版、来源锁、文件清单和完整差异。遗漏、重复、拒绝或过期记录均不发版。模型独立提供建议，无发布权限。

`Inspect candidate` 的任务成功仅代表检查执行完毕。查 `status.json` 区分 `HOLD`、`UNCHANGED` 和 `REVIEWED`。HOLD 保留审查证据，不生成发布凭据。硬错误使检查失败。`Rebuild reviewed release package` 只读重建已审来源锁，复核 main、release 和二次构建的文件摘要，输出可核验的文件包。工作流不直接推送订阅分支。独立发布时只接收与当前提交及父版本一致的原件。用户无需在 GitHub 填写审核字符串。既有模块和终端实际加载另行验证。

### 已审候选包

把同一份 `fresh` 附件中的 `status.json` 和 `sources.lock.json` 按原字节放入 `candidates/<完整请求摘要>/`，在 `decisions.json` 为该摘要附上完整技术审批。建议每个 PR 只处理一批。合并到 `main` 后，打包任务从这次推送前后的差异定位候选，检查当前 `release`、来源锁和全部审批，再重建两次并上传附件。没有唯一匹配的审批、内容过期或缺项时停止。自动入口不会改用旧锁。

如需重试，在主线手动运行打包任务并指定完整请求摘要。只有手动留空才使用已发布的来源锁，无实质变化时只保留检查记录。`distribution` 附件仍须与独立重建的完整快照逐个文件比较。此流程不会写入 `release`，也不会切换客户端。

只改分类且沿用已发布来源时，可单独新增一份带 `manual_release` 的审批。`base` 填当前 `release` 完整提交号，`lock` 填其 `sources.lock.json` 的 SHA-256。不要在同次变更增删候选或改动既有审批。推送任务只提示等待手动重建，不生成候选包或发布凭据。PR 仍执行两种检查，正式打包仍须在主线手动留空运行并通过完整审核及双重重建。

### Muse 与 Meta AI

[Meta 的 Muse](https://muse.ai/) 沿用 `OtherAI`。人工核对的八个后缀取自 [V2Fly 固定版本](https://github.com/v2fly/domain-list-community/blob/3a53715eba601416e75ec5b656bf8ca2f7d08dcb/data/meta-ai) 和 [上游 #4348](https://github.com/v2fly/domain-list-community/pull/4348)。`policy.py` 维护这个小集合，之后的变更仍须审核。保留 `Meta` 社交规则的顺序。共享登录、通用 CDN、`meta.com` 整个父域和共享 IP 段均不扩入 AI 组。

## 数据与许可

各端文件均应附带 [来源和许可声明](NOTICE.md) 及 [AppleFlow MIT 全文](licenses/AppleFlow.txt)。本项目代码和整理后的规则按 [GPL-3.0](LICENSE) 分发，保留以下各来源声明。输出经过筛选、重排、去重和格式转换。修改日期见对应发布提交。建议连同源码、来源锁和许可文件一起保存。

- [Loyalsoldier/surge-rules](https://github.com/Loyalsoldier/surge-rules) 的 `ruleset/direct.txt`、`proxy.txt`、`telegramcidr.txt` 提供基础表与 Telegram 网段，GPL-3.0。上游列出 v2ray-rules-dat、domain-list-community 等数据来源。
- [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community) 提供服务分类，[MIT](licenses/V2Ray.txt)。仅读取显式选择文件的域名条目，按需选取子分类，跳过自动嵌套、正则和关键词。国内分类忽略标有 `@!cn` 的条目，其他父域名仍可能覆盖它们。
- [VPSDance/ai-proxy-rules](https://github.com/VPSDance/ai-proxy-rules) 提供 AI 文件，[MIT](licenses/VPSDance.txt)。取国内域名、海外独立服务及少量明确选用的其他服务，排除进程、ASN 和 IP 类匹配。另见其[逐服务来源](https://github.com/VPSDance/ai-proxy-rules/blob/main/STATUS.md)。
- [SynlenceRule](https://github.com/SynlenceLab/SynlenceRule) 仅用于统计对照，不发布其原表。设计参考 [NodeSeek 讨论](https://www.nodeseek.com/post-1151412-1)。

## 暂缓新增覆盖

`policy.py` 的 `STAGED_SUFFIXES` 保存本批暂缓的后缀及来源分组。`audit/preserved.json` 记录本次实际移除的条目。这些域名继续交给原客户端后续规则处理，千问已有的精确主机保留 ChinaAI。

采用某个后缀前，先在副本中同时检查所有来源分组和 `cases.txt` 的本域、下级断言，分析 `pending.json`，核对锁和旧新首项。不要把新增清单整体视为已通过人工审查。
