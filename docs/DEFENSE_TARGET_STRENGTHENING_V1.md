本支线已完成 amax77 上的 15 种子攻击引导范围：226 safe、7,579 unsafe、4,045 项未获攻击核规则解锁、unknown 0。五个种子发现不损失原覆盖的 166/192→168/192 增强，seed 118 最高为 170/192，但交换了部分覆盖。全部 226 份正证书已在新 guarded 任务中逐份独立重放并正常汇出，得到 222 份完整去重策略及保留全部目标能力的 117 份精简库，统计、哈希和实际索引见 [DEFENSE_TARGET_EXPORT_V1.md](DEFENSE_TARGET_EXPORT_V1.md)。下面保留矩阵定义及此前小控的独立范围。

`certificates/defense-target-strengthening-v1/matrix.json` 的 SHA256 是 `d19d3fcd89440024c994dfe0a89cfa3aa3360c5986f9c3b6a3bc2c345b326981`。矩阵对应 15 份联合种子在来源几何中的 30 个出现。每种子有 4–16 个相关交集，共 156 个单项加入问题；15,510 项允许修改在包含极小化后合并为 11,850 个不同目标族。原始修改列表仍保留，因此加入更小目标导致旧目标成为冗余时，不会丢失其修改来源。

相关交集严格来自：将一种原有块策略换为联合种子后，原基线覆盖但新组合未覆盖的物理七连线。在该胜线中只取被替换块类型的实际交集，不加入别的无关目标。每个种子仍是补回 2 类、失去 12 类，从 176/192 变为 166/192。矩阵保存未折回周期的胜线起点、方向、块平移、格子掩码和物理点坐标；两个块类型的出现分别记录，不能把它们当作两种新的局部博弈。

范围分成两层。第一层不主动放弃任何继承任务，加入一个相关交集。第二层允许同时加入一个或两个相关交集，但只有在第一层已经独立重放的攻击核中出现的旧三格或四格目标，才可成为被放弃的那一项。两个新增跨块缺口始终受保护；若加入更小目标使其中一个缺口目标冗余，证书仍须保护它，不能仅凭目标列表长度判断。攻击核预算耗尽时保留已重放的原攻击，并不宣称核最小。

矩阵显式列出了整个零/一项长任务交换的候选包络，运行时另行记录哪些修改获得上述攻击核依据。`ineligible_by_attack_rule` 不是不可守。`closed_within_attack_guided_scope` 只表示本次选择的阶段及由这些第一层攻击解锁的范围已全部有答案，不表示完整 11,850 项包络全部不可守；若有 unknown 或预算截断，该标记为假。

求解使用残余局部博弈 oracle，正负结果都生成证明后调用独立 Python 检查器。负结果可依照目标包含关系复用已重放攻击：要求候选的每个相关攻击目标都包含一个候选保护目标，不能只因涉及相同格子就排除。正结果写入完整证书，并重新调用 `verify_partial` 和 `line_report` 检查每个来源出现的整体覆盖。正结果还保存完整胜线编号集合、相对种子及基线的获益/损失集合，以及新覆盖胜线由哪些具体块交集接管；覆盖总数相同的不同集合不会合并。

本地小控使用 `/tmp/connectplay-local-residual-v3`，没有启动远端队列：

| 小控 | 已核验结果 | 整批用时 |
| --- | --- | --- |
| `local-control-seed582` | 原种子完整正证书重放；4 个单项加入均不可守 | 45.503 秒 |
| `local-control-swaps582` | 接续上述记录，前 20 个候选均有攻击；达到候选数量上限 | 44.473 秒 |

第二批的 20 项包括第一批的 4 项复用，因此两批合计为 20 个不同负候选。第一批的四个最终攻击分别重放 400、11、132、332 个状态。小控时间主要用于重放已有的大型联合正证明；搜索、证明生成、独立重放和攻击缩小的时间分别保存。第二批达到上限，不能宣称种子 582 的有限邻域已经闭合。

入口如下，输出目录必须是新目录：

```sh
PYTHON tools/prepare_target_strengthening.py NEW_MATRIX.json --source-root SOURCE_ROOT

PYTHON tools/run_target_strengthening.py MATRIX.json NEW_OUTPUT \
  --binary RESIDUAL_V3_BINARY --source-root SOURCE_ROOT --workers 8 \
  --phase all --search-seconds 15 --proof-seconds 60 --max-states 5000000 \
  --minimize-seconds 2 --minimize-states 100000 --seed-seconds 3600 \
  --min-free-gib 8 --stop-at 2026-09-06T00:59:00+00:00
```

`--seeds 37 86 118` 可建立互不重叠的种子分片；默认运行全部 15 个种子。`--phase singles` 只运行第一层。`--resume-from OLD_OUTPUT` 会重新绑定矩阵哈希并核验旧正负答案，再在新目录内接续，unknown 不排除再次搜索。每个种子拥有独立的 `configuration.json`、追加式 `events.jsonl`、逐候选 gzip 证明和结束时生成的 `summary.json`；总队列保留 `launch.json` 的矩阵、二进制和源码哈希。

建议首先在 amax77 分配 8 个空闲 CPU 工作进程，每种子总预算 3,600 秒。这一建议仍须由 root 扣除现有任务和保护余量后决定。每项局部搜索默认上限 500 万状态，搜索 15 秒，证明生成另给 60 秒。新查询开始前保留距离 08:59 北京时间至少 120 秒的结束余量，完整证明重放仍由外部已登记守护器负责绝对截止。所有远端代码、数据、临时文件和输出必须在 `/home/amax/xzq/` 下，不执行任何删除或清理；时间或磁盘余量不足时停止追加工作。

实现位于 `src/connectplay/target_strengthening.py`、`tools/prepare_target_strengthening.py` 和 `tools/run_target_strengthening.py`。5 项测试覆盖有限修改来源、攻击核解锁条件、真实物理覆盖及证明篡改拒绝、攻击蕴含方向，以及超时仍保持 unknown；运行 `.venv/bin/python -m pytest -q tests/test_target_strengthening.py` 全部通过。上述文件的 Ruff 检查通过。
