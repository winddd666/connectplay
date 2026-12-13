# 28/30/32 格历史前沿续搜入口

2026-09-05，残余超图 oracle 已扩到 32 格，本轮把此前 70 个未决配置整理为
独立可运行、可恢复的覆盖搜索输入。这里尚未报告 70 个配置的新胜负结论。

## 范围与来源

`certificates/defense-large-area-v1/frontier.json` 包含恰好 70 个历史参数配置：

| 局部格数 | 配置数 | 第十轮 unknown_templates 索引 |
| --- | ---: | --- |
| 28 | 20 | 9–28 |
| 30 | 30 | 29–58 |
| 32 | 20 | 59–78 |

所有配置均来自 `certificates/defense-round2/larger/results.jsonl` 的 224 条原始
记录，旧局部预算为 10,000 状态。新输入逐项保存第十轮索引、原归档行号、旧
`case_index`、两份完整父记录以及哈希。生成器确认每项几何、k、面积、状态一致，
确认无参数重复，并检查数量恰为 20/30/20。它没有把任何未决结果当作不可守。
这仍只是登记的有限参数族，不代表所有同面积周期几何。

输入 SHA256：
`18c2f4cba1e65365dac465fe4106e4abcba1bcd38dbb3a15410d6e398dcd633a`。

```sh
.venv/bin/python tools/prepare_large_area_frontier.py \
  certificates/defense-large-area-v1/frontier.json --verify
```

这条命令重新读取两份历史父文件并重建预期输入，任何父映射或配置篡改都会失败。

## 可证初始下界与搜索

新入口 `tools/search_large_area_coverage.py` 只使用 `BandTiling` 与
`block_coverage.search_coverage`，没有修改旧 `block_search.synthesize`。
默认 oracle 为独立检查 DAG 的 `ResidualLocalGame`，使用冻结的 v3 静态二进制。

搜索前先生成完全配对的局部策略。候选包括连续编号、物理坐标排序、近邻贪心和
固定随机种子配对，再通过完整 `line_report` 比较覆盖，并对各块类型做两遍逐项
改进。每个二格分量的策略只有两条回应，独立检查访问三状态；外层证书通过
分量组合证明整个 28/30/32 格局部策略安全。因此初始化不需要展开大的落子历史。
此步骤寻找一个可证下界，不声称找到了最优配对。

默认 `candidate_mode=improve` 优先寻找比已证下界更好的任务集。
`--skip-unresolved` 允许暂时跳过预算耗尽的任务，但这些跳过只约束探索求解器。
只有已重放的攻击证书才能限制证明用的上界；未决任务无法建立排除或最优结论。

```sh
.venv/bin/python tools/search_large_area_coverage.py \
  certificates/defense-large-area-v1/frontier.json /tmp/large-area-case00 \
  --case-index 0 --native /tmp/connectplay-local-residual-v3 \
  --seconds 600 --max-states 5000000 --local-seconds 60 \
  --skip-unresolved
```

`--case-index` 是新输入中的零基索引 0–69，不是原归档的 `case_index`。
可使用 `--initialization empty` 或 `--candidate-mode preserve_model` 作对照。
`--seed` 控制随机化，`--pairing-random` 默认每块类型 24 个随机配对。

输出包括完整配置、逐事件日志、原子替换的 `checkpoint.json.gz`、最终结果及
独立 `verification.json`。结果先保存再进行最终核验，只有核验成功才写入
`verification.json` 和摘要。续跑使用新的输出目录及
`--resume old-run/checkpoint.json.gz`；几何或 k 不同的恢复记录会被拒绝。
`--attack-source` 可重用同格数、经过局部检查的其他覆盖搜索攻击证书。

服务器运行必须放在 `/home/amax/xzq/`。本入口只使用 CPU，没有 GPU 依赖。

## 已完成的入口验证

真实首项 `area28-legacy120` 通过默认配对获得 **84/224** 的已证初始覆盖。在
10,000 局部状态、两轮的入口测试中，两项尝试保持未决，已证覆盖仍为 84/224；
保存了两份局部组件证书与两份完整未决记录，最终独立核验通过。这个短测试只
验证整个流程，没有探索完整配置。

新增集成测试使用独立生成的 70 条轻量父记录，验证映射和篡改拒绝、非零初始
下界、搜索产物检查，以及恢复运行保持已证下界。最后一次测试通过，用时
41.20 秒（包括 sanitizer 编译），相关 Ruff 检查通过。

`certificates/defense-large-area-v1/` 保存输入、入口源码快照、真实短测试产物及
`preparation-checks.json` 的哈希清单。冻结入口 SHA256：

- `prepare_large_area_frontier.py`：
  `b3df48f9e02805b8a4aa1d0e55c931342b5b510c87444400995feaf6450cc01b`
- `search_large_area_coverage.py`：
  `385a051214faab77e41a41758ad5a19fa7cc4a00a319cd3f6c4384c83e188712`

后续应对 70 项分别运行足够预算，再按经过检查的覆盖增量、可重用攻击核心和
局部未决任务分配资源。即使某项给出 `optimal`，结论范围也只限该已登记周期
几何与准确记录的目标模型。
