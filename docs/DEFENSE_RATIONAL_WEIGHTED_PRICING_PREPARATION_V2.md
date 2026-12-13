# 有理权重定价准备：11017 列历史输入

`certificates/defense-rational-weighted-pricing-v2/` 保存 g0 / g1 两个实际几何的完整有理权重输入、原 extended 问题与结果、小普通初值及矩阵。该批没有创建远端目录，也没有启动服务器 oracle。根代理在 2026-09-05 23:18 UTC 暂缓此权重：新标签运输已经突破 g1 / kind1 的原最大值。后续必须使用独立目录和重新绑定的新权重，历史文件保留。

普通初值独立从全部 291 个已释放的 ordinary 目标族评分；没有把运输元数据当作 ordinary 证明。g1 的 kind0 选旧库 index42、kind1 选 index155，分数分别 97811 / 97613，尺度 5998、门槛 97812 / 97614。g0 两种 kind 都选旧库 index155，分数 1558074 / 1552104，尺度 96000、门槛 1558075 / 1552105。所选完整普通证书各约 23 KB，源库字节 SHA、数组索引和完整目标集合一致；正式任务内仍要重新检查完整防守证明。

g1 wrapper SHA `c40a0bc44e4894900d18970a80326bdaef3c85fe3aec89ad8331f69d927ba969`，矩阵 SHA `cf51e48aeba38405cccd5a5d207d6f5dcb72cefc03711fe83b59700fcc467fb7`；g0 wrapper SHA `7df55ca42108d8b1802446ed7efca40523a0f92a378dae4a868ff83418bf0bbd`，矩阵 SHA `89912a10d820b263e9b40b6dd3e938f2d778cf70bd3c297b62db1121cd639906`。每份原 wrapper 的全部 `extended_proof_binding.input_files` 已按字节 SHA 复制，保留实际问题与结果。

新增 `tools/freeze_rational_weighted_round.py` 仅生成新覆盖包，不启动任务。它绑定两种实际问题、新 wrapper、普通初值评分记录和 extended 原件，继承容量 96 的完整冻结依赖，完整负例与原终审按 SHA 从容量 96 已完成目录复制。正式 runner 使用 1200 秒纯搜索、600 秒终审、2400 秒全程守护，局部 45 秒 / 5M 状态 / 120 秒子进程；无 raw 容量下限。候选来自全部真实完整交集，unknown 仅影响探索，不加入严格证明求解器。

真实 g1 问题通过已有 runner 的完整输入检查，附带三个 native 微型控制分别得到 `safe`、`threshold_infeasible` 和 `local_limit`，均独立核验通过。报告位于 `g1/runner-control-v2/review.json`。第一次控制调用在缺少相对 `src` 文件的临时 cwd 内运行，独立 verifier 的源码哈希读取拒绝，结果按设计保存为 `verification_pending`；随后在完整源码 cwd 运行通过，旧输出未删除。此问题属于控制启动目录，不涉及数学模型改动。

部署仍需使用当时未被已知新构件突破的权重。输入上界覆盖其明确列出的能力和块内所有静态配对；它不声称约束所有动态防守。一次定价成功只给出超过该固定权重最大值的新局部构件，不能自动视为全局防守。
