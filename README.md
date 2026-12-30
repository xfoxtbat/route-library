# Route Library · 应用分流库

国内应用优先直连，海外服务独立选择出口。同一份分类生成 Surge `RULE-SET` 和 Mihomo `classical`。只提供规则和配置片段。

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

使用 Python 3.11 或更新版本。另将已审 `sources.lock.json` 复制到源码副本，第一步用 `python3 build.py --locked` 可按锁定版本重建，依赖上游仍提供对应对象。`--match` 离线列出域名命中的所有组，首项优先，不模拟 DNS、IP、模块或客户端状态。调整分类改 `policy.py`，同时改 `cases.txt`。`!` 开头的测试禁止指定分类命中。

[统计](https://github.com/xfoxtbat/route-library/blob/release/report.json) 中总量按组相加，组间可重叠。[命中细节](https://github.com/xfoxtbat/route-library/blob/release/audit/matches.json) 与[两张大表的交集](https://github.com/xfoxtbat/route-library/blob/release/audit/overlap.json) 可追溯首选。[交叉检查](https://github.com/xfoxtbat/route-library/blob/release/audit/comparison.json) 仅用第三方列表中带点的精确域名或后缀本身作为样本。`direct` 代表明确直连，`policy` 代表交给策略组，`geo-or-final` 代表仍需 IP 判断或兜底。域名数不代表请求比例。

## 优先规则与升级

从 `b22226c` 升级时，请按新版示例补入下列两张表。手动运行 Inspect candidate 时勾选 `locked` 可沿用上次发布的上游版本，只更新分类逻辑。定时构建继续获取最新上游。旧配置若只更新原有列表，无法获得两个新增的优先表。`GoogleCN` 和 `ChinaApps` 自身也有增量，跟踪动态版本的订阅者需检查其顺序。

- `GooglePriority` 放在 `GoogleCN` 之前，和 `Google` 共用 Search，精确处理 Scholar。`GoogleCN` 增加精确的 `services.googleapis.cn`。
- `MicrosoftPriority` 放在 `MicrosoftLocal` 之前、Copilot 和 OneDrive 之后，和 Microsoft 共用 Office。Teams、cloud.microsoft 用后缀，Graph 用精确匹配。登录基线不变。
- `ChinaApps` 补上海迪士尼、国服英雄联盟及 LPL 后缀。若采用自有组名，按 `mapping.json` 和 `examples` 的顺序对应。客户端模块及已有精确例外优先核查。

`NONE` 要求所有域名表无命中。`python3 review.py` 使用 `previous/` 的既有发布副本比较首项，生成 `audit/first-changes.json` 和 `audit/mixed.json`。`*.` 在此表示去掉精确匹配后的默认子域行为，更具体的子域仍可覆盖。已知变化按前后组和策略成对列在 `reviewed.json`。新增边界逐项审查，查看 `pending.json` 中的 `baselineLock` 和 `newCoverage`。经人工确认的条目写入 `coverage.json`，外层键采用完整 `baselineLock`，内层键为基名或默认子域，值为其原始前后组和策略数组。每项分别评审，基线或锁改变需重新确认。`derived` 单列其他精确主机下的继承变化。新增单标签后缀和网段变化须独立修订策略。

`anchors.json` 固定首次完整发布清单摘要、对照数量、三份来源的两套已核对记录和其他选中输入的正则摘要。每次构建均校验规则类型、内容和重复次数，忽略顺序、空行和整行注释。三份来源中普通记录调整也会被拦，请审阅实际输入后单独调整锚点。不得通过把当前数量自动认作新锚点处理缩量。`snapshot.json` 保存后续正式快照的完整文件摘要。审查、报告等差异文件不是单独交付的理由。

## 审批和交付

PR 并行检查旧锁和最新来源。Inspect candidate 在 main 上进行只读检查，失败保留差异证据，成功且内容变化才输出 14 天有效的待审文件。手动运行 Manual approved distribution，提供成功检查的 run ID、同份 `receipt.json` 中的 baseline、candidate、lock 三个 SHA-256，并输入 `APPROVE`。建议在仓库设置中为 `approved-release` 环境启用独立审批人。工作流核对运行来源、分支提交和摘要，按原锁重新执行三阶段，复核 main 和 release 当前指向后，仅交付 `approved-…` Actions 文件包。不会更新订阅分支或推送代码。订阅端切换仍须独立安排，并保留原 SHA 和内嵌清单。

## 数据与许可

本项目代码和整理后的规则按 [GPL-3.0](LICENSE) 分发，保留以下各来源声明。输出经过筛选、重排、去重和格式转换。修改日期见对应发布提交。建议连同源码、来源锁和许可文件一起保存。

- [Loyalsoldier/surge-rules](https://github.com/Loyalsoldier/surge-rules) 的 `ruleset/direct.txt`、`proxy.txt`、`telegramcidr.txt` 提供基础表与 Telegram 网段，GPL-3.0。上游列出 v2ray-rules-dat、domain-list-community 等数据来源。
- [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community) 提供服务分类，[MIT](licenses/V2Ray.txt)。仅读取显式选择文件的域名条目，按需选取子分类，跳过自动嵌套、正则和关键词。国内分类忽略标有 `@!cn` 的条目，其他父域名仍可能覆盖它们。
- [VPSDance/ai-proxy-rules](https://github.com/VPSDance/ai-proxy-rules) 提供 AI 文件，[MIT](licenses/VPSDance.txt)。取国内域名、海外独立服务及少量明确选用的其他服务，排除进程、ASN 和 IP 类匹配。另见其[逐服务来源](https://github.com/VPSDance/ai-proxy-rules/blob/main/STATUS.md)。
- [SynlenceRule](https://github.com/SynlenceLab/SynlenceRule) 仅用于统计对照，不发布其原表。设计参考 [NodeSeek 讨论](https://www.nodeseek.com/post-1151412-1)。

## 暂缓新增覆盖

`policy.py` 的 `STAGED_SUFFIXES` 保存本批暂缓的后缀及来源分组。`audit/preserved.json` 记录本次实际移除的条目。这些域名继续交给原客户端后续规则处理，千问已有的精确主机保留 ChinaAI。

采用某个后缀前，先在副本中同时检查所有来源分组和 `cases.txt` 的本域、下级断言，分析 `pending.json`，核对锁和旧新首项。不要把新增清单整体视为已通过人工审查。
