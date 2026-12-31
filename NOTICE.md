# 规则来源与再分发说明

本项目自 2026-12-31 这一版起提取 AppleFlow Core 分流并按各客户端格式生成。精确修改日期可查各发布提交。调整包括按业务筛选、合并、去重、排除公共后缀、拆分 DNS 与 IP 及格式转换。上游并未背书本项目。

- Kianuni 的 [AppleFlow](https://github.com/Kianuni/AppleFlow) 只采用 Siri-Direct、Apple-PCC 核心逻辑。Copyright (c) 2026 Kianuni，附 [完整 MIT 声明](licenses/AppleFlow.txt)。来源锁的 afCore 用于交叉检查，绝不执行。
- v2fly [domain-list-community](https://github.com/v2fly/domain-list-community) 附 [MIT 声明](licenses/V2Ray.txt)。[VPSDance](https://github.com/VPSDance/ai-proxy-rules) 附 [MIT 声明](licenses/VPSDance.txt)。聚合源内部各原始贡献可能另有条件。
- [Loyalsoldier/surge-rules](https://github.com/Loyalsoldier/surge-rules) 提供基础和 Telegram CIDR。保留 [GNU GPL v3 全文](LICENSE)。可查其 [构建来源](https://github.com/Loyalsoldier/surge-rules/blob/master/.github/workflows/run.yml) 和 [geoip 声明](https://github.com/Loyalsoldier/geoip#license)。二级来源含 CC BY-SA 4.0、LGPL 等声明，具体范围应按源核对。
- SynlenceRule 仅做对照统计。未将 MagicRule、OverseasAI 或 blackmatrix7 正文加入生成源。

各端分流表随同版仓库按 GPLv3 分发。请保留本说明、LICENSE、licenses、sources.lock.json 和变更记录。单独转发订阅表时也请一并提供这些文件和对应源码。完整生成脚本、测试和来源锁在 [发布分支](https://github.com/xfoxtbat/route-library/tree/release) 对应提交。请使用该提交的不可变地址，按 README 重建。来源锁记录实际输入，不能证明每个间接来源的历史归属或永久可下载。
