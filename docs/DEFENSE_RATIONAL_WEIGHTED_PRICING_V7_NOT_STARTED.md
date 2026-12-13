# 11030 列最终定价准备：未启动

四份 v6 正式结果与旧 11026 列合并后，两几何均重新得到覆盖声明库及所有块内静态配对的精确 176 上界。g0 wrapper SHA `2e7d576e6959b204e1d2dff65f3c78e1ce6606bb5864ead5dc8fe894b6065248`，尺度 45、两个严格阈值 727；g1 SHA `9d83fa543296c074cdb4759ab594c921f944aa5ecfc4ceed2d1f0e77e521a826`，尺度 180、两个阈值 2905。原件位于 `certificates/defense-arbitrary-label-loop-independent-v1/round11030-v1/geometry-000/` 和 `geometry-001/`，完整 source/geometry/Fraction 冷核通过。

准备时重价全部 299 份普通证书目标族，包括 v5/v6 全八份新普通池。metadata 位于 `certificates/defense-rational-weighted-pricing-v7/ordinary-metadata.json`，SHA `c506a537dc84eaf39326c222192421d7b147a86d5ad826c2c6ed6d17d74da928`。g0 初值选旧 index 155/42，得 726/726；g1 选 42/155，得 2904/2904。所有新目标族参与评分，没有将运输元数据当成普通初值。

首次临时生成脚本通过宽泛的 295→299 文本替换更新目标族数量时，同时改变了替换表达式中的 SHA 字符串，导致输出脚本仍保留旧 metadata SHA。精确字节断言正确拒绝准备，未创建远端研究任务。失败原件保留在 `certificates/defense-rational-weighted-pricing-v7-g{0,1}/prepare_inputs.py`。修复采用完整字段替换，保留检查，未绕过断言；新目录 `defense-rational-weighted-pricing-v7b-g{0,1}` 的实际问题/初值/权重全部绑定成功。

修复准备时已超过根代理指定的北京时间 08:34 最后启动点，按其指令不再启动新长 oracle。两个 corrected 包只供审阅，未进行新的 source 重放、case controls、搜索或终审，不形成 safe、UNSAT 或上界结论。`certificates/defense-rational-weighted-pricing-v7/not-started-index.json` 绑定每份 NOT_STARTED 记录及失败原件。

准备预算为每题 300 秒纯搜索、完整 600 秒终审，整体 1260 秒，独立截止 08:55；由于本次未启动，这些只是配置。v6 运行中的冻结代码与结果没有被改动。数学模块仍 `354d8a5e…`，本次只给新冻结器增加 300 秒选项及经授权的 08:55 上限。
