# 第二轮：扩大七子局部结构搜索

研究从 2026-09-04 开始，规则仍为 `rules-v1`。本轮实际扩大了结构搜索，允许完全重选局部目标、不同块类型使用不同策略，以及改变块形、面积和周期。没有以神经网络胜率代替防守证书。

## 最终结果（2026-09-05）

**没有找到可证明七子后手不败的局部块构造。** 按完整参数去重后，本轮处理了 1,941 个 G7 模板配置：603 个被排除，1,338 个仍因局部求解或证书提取预算不足而未判定。

| 范围 | 本轮检查配置 | 排除 | 未判定 |
| --- | ---: | ---: | ---: |
| 12 格 | 379 | 379 | 0 |
| 16 格 | 70 | 14 | 56 |
| 18 格 | 406 | 18 | 388 |
| 20 格 | 244 | 10 | 234 |
| 24 格 | 600 | 10 | 590 |
| 28、30、32 格 | 70 | 0 | 70 |
| 本轮其他面积配置 | 172 | 172 | 0 |
| 合计 | 1,941 | 603 | 1,338 |

603 个排除中，114 个有无法保护的单格交集线，438 个在双格必要条件阶段冲突，51 个需加入已独立重放的局部攻击证书才得到矛盾。最后一项不是对某个固定白方策略的单盘反例，而是针对所选局部目标、覆盖所有白方回复的有限攻击策略。

12 格最初还剩 7 个低预算未决模板；随后将局部预算提高到 500,000 个状态、100 轮候选修正，7 个全部得到排除。这关闭了**本轮声明的 12 格模板范围**，没有排除所有其他 12 格形状或跨块协同策略。

1,724 项广泛筛查通过断点续跑全部扫描完成；高预算批次在 600 秒预算内深入处理了其中前 489 项，不应当写成全部模板都经过高预算搜索。结果合并时优先保留确定结论，仍未判定的同一模板保留较高局部预算的记录。

全部批次的落盘证书及排除约束已用 `verify_blocks.py` 复查；15 项相关测试和 Ruff 检查通过。八子正向对照成功，不计入七子的成功数。

## 搜索对象与边界

每个块由 h 行组成，每行 w 格；每一行有独立的水平偏移。按行偏移切分整条三行或多行带，再用镜像、带间错位和周期重复覆盖无限棋盘。每块面积 w*h 必须为偶数，保证在块内黑先白后的交替回应可以持续进行。

相比第一轮，本轮开放了以下自由度：

- 所有旧保护目标都可删除；目标从全局七连线与块的交集中重新选择。
- 不同带、不同横向周期位置的块可以使用不同目标集合和不同局部策略。
- 行偏移允许平行、阶梯、折返等形状，不限于八子的 `(0,1,2)`。
- 小块不再限于 12 格；在预设族中扩展到 32 格。

仍然要求块互不重叠，白棋在黑棋刚进入的那一块内回应，并以局部安全性质组合成全局防守。这里不包含全部连通多格形状，也不包含不等行宽、任意旋转混铺、跨块应对或非周期策略。

## 如何搜索

### 有限化覆盖，而不是截断棋盘

先枚举一个完整平移周期内的所有起点和四方向。每条七连线始终按实际整数坐标生成，包括跨周期、跨块和负方向。对每一条线，记录它与各块的交集 M。

定义布尔变量 `guard(kind, M)`，表示这种块类型的防守保证黑方不能占满 M。每条全局线至少选择一个这样的保证。单格交集不能作为保护目标，因为黑方可以首先占据那个格点。

固定铺法和块类型后，使用完整交集作为候选，并不会遗漏“局部保护集合覆盖所有全局线”这类构造：假如原策略能阻止 E 且 E 是 M 的子集，那么该策略也能阻止 M。用完整交集替换更小的 E，只会减弱局部防守要求。因此，成功的任意子集方案都能转化为候选池中的方案。

这个完整性仅针对声明的铺法、块类型周期和上述组合方式，不是对全部七子策略的完整搜索。

## 本轮预设族

| 批次 | 明确的参数范围 |
| --- | --- |
| `control` | G8 正向对照；原 12 格铺法的 G7 共用策略和分类型策略两种检查 |
| `periods` | 12 格阶梯块；横向 1、2、3、4 块为周期；四种两带或四带方向序列；四种带间错位，共 64 项 |
| `shapes-screen` | w、h 各为 2..6，面积为偶数且不超过 24；每次行偏移增量为 -1、0、1；第一个非零增量取正以省去整体镜像；枚举全部带间水平相位，共 1,724 项 |
| `shapes` | 对同一个 1,724 项族采用更高的局部预算，按时间预算只深入处理其中一个前缀；不是新的结构族 |
| `larger` | w 为 2..8，h 为 2..12，面积为偶数且在 14..32；平直、直阶梯、往返、两行一阶、先升后降五类偏移（去重）；两种相位，共 224 项 |
| `frontier12` | 从初次汇总中筛出的 7 个未决 12 格配置，加大局部预算补查；全部有局部攻击证书支持的排除 |

除明确共用策略的对照外，每个带类型和横向周期位置都有独立的局部目标变量。更大的周期允许更多策略类型，不要求所有块采用同一张防守表。

这些数字是**模板配置数**，不是互不等价的新棋形数。不同参数族可能重叠，几何同构也未全部归并。`aggregate.json` 会按 k 和完整参数精确去重，并优先保留有确定结论的记录，避免把加深重跑重复计算为新成果。

### 精确局部游戏与反例约束

Z3 负责选择满足覆盖的目标组合。随后，精确 Maker-Breaker 求解器检查各块能否同时守住所选目标。没有采样；一旦达到状态预算，返回 `unknown`，不会当作可守或不可守。

局部失败时，尝试删除不必要的目标，得到一个较小的不可守目标集合。保存黑方攻击策略，并由另一个使用集合运算的检查器枚举所有白方回复。只有通过重放的反例，才允许向 Z3 加入“这些目标不能同时被选择”的约束。

最终排除某个模板，需要覆盖约束与所有已验证反例约束一起不可满足。找到候选则需要每种块类型的白方防守证书及全局覆盖同时通过。

另有一个直接的必要条件：两个受保护双格不能共享同一个格点。例如同时保护 `{a,b}` 与 `{a,c}`，黑方先占 a，白方只能堵 b、c 中的一个，黑方再占另一个即可完成目标。这个三步攻击无需搜索，可直接作为约束。

## 已确认的结构性结果

在八子的原 12 格铺法上，即使完全重选第一轮列出的 39 种局部交集，覆盖要求与双格不相交的必要条件也已经矛盾。因此，在该铺法及声明的块类型设置中，仅改变旧目标或回应顺序仍然不能得到七子覆盖构造。

把八子作为正向对照，搜索器从覆盖约束自动找到了可守组合，并通过完整证书检查。它并非硬编码输出第一轮的九个目标。这只能校验搜索器能够发现已知可行场景下的构造，不能保证七子的搜索范围充分。

## 结果文件

每个实验目录包含：

- `summary.json`：预设族、预算、Z3 版本、计划和实际处理数量，以及是否扫描完该族。
- `results.jsonl`：逐模板的实际结果、局部攻击证书、成功候选的防守证书。

结果状态的含义：

| 状态 | 含义 |
| --- | --- |
| `excluded_singleton_line` | 有一条线在每块内至多一格，无法靠块内保护覆盖 |
| `excluded_pair_constraints` | 覆盖要求与双格不能相交的条件冲突 |
| `excluded_local_games` | 加入已重放的局部攻击反例后，覆盖问题不可满足 |
| `unknown_local_budget` | 至少一个局部搜索或证书提取耗尽预算，仍未判定 |
| `unknown_round_budget` | 候选修正轮数用完，仍未判定 |
| `unknown_smt` | SMT 求解未得到确定答案 |
| `candidate` | 所声明 k 的局部防守和覆盖均通过；必须看 k，不能把八子对照算作七子成功 |

`completed: true` 只表示预设族中的模板都经过处理，**不表示其中的 unknown 已解决**。

## 下一步优先级

首先集中处理 `aggregate.json` 的 `unknown_templates` 中面积为 16 的 56 个模板。它们通过了当前几何必要条件，但这既不是后手可守的证据，也不是比其他结构更可能成功的概率判断；优先处理只是因为它们是当前最小的未决局部游戏。

提高精确局部求解能力比继续扩大参数列表更有价值。可以沿用仓库已有 C++ 位集搜索的方式实现更快的局部求解，并加入经过验证的对称性归一；覆盖层和独立证书重放层保持不变。评价指标应是将多少 unknown 转成可核验的候选或排除，而非对弈胜率。

若这些方向继续失败，再有针对性地引入不等行宽的块、不同形状混铺、或有限状态的跨块回应。不能根据本轮的 603 个排除，把所有局部结构路线一并否定；也不能把剩下的 1,338 个 unknown 当成潜在成功结构。

## 验证与复现

新增研究依赖 `z3-solver>=4.15,<5`，放在可选的 `research` 依赖组中。本轮使用 Z3 4.16.0；标准游戏运行不需要它。

```sh
uv pip install --python .venv/bin/python 'z3-solver>=4.15,<5'
.venv/bin/python tools/search_blocks.py --preset control --output certificates/defense-round2/control --verify
.venv/bin/python tools/search_blocks.py --preset periods --output certificates/defense-round2/periods --verify
.venv/bin/python tools/search_blocks.py --preset shapes --output certificates/defense-round2/shapes-screen --verify --max-states 3000 --max-rounds 3 --seconds 300
.venv/bin/python tools/search_blocks.py --preset shapes --output certificates/defense-round2/shapes-screen --verify --max-states 3000 --max-rounds 3 --seconds 300 --resume
.venv/bin/python tools/search_blocks.py --preset shapes --output certificates/defense-round2/shapes --verify --max-states 200000 --max-rounds 50 --seconds 600
.venv/bin/python tools/search_blocks.py --preset larger --output certificates/defense-round2/larger --verify --max-states 10000 --max-rounds 10 --seconds 300
.venv/bin/python tools/search_blocks.py --preset frontier12 --output certificates/defense-round2/frontier12 --verify --max-states 500000 --max-rounds 100 --seconds 300
.venv/bin/python tools/verify_blocks.py certificates/defense-round2/control
.venv/bin/python tools/verify_blocks.py certificates/defense-round2/periods
.venv/bin/python tools/verify_blocks.py certificates/defense-round2/shapes-screen
.venv/bin/python tools/verify_blocks.py certificates/defense-round2/larger
.venv/bin/python tools/verify_blocks.py certificates/defense-round2/shapes
.venv/bin/python tools/verify_blocks.py certificates/defense-round2/frontier12
.venv/bin/python tools/summarize_blocks.py certificates/defense-round2
.venv/bin/pytest -q tests/test_block_search.py tests/test_defense.py
```

工具会写入指定输出目录；复现实验请使用新目录以保留旧记录。总秒数预算在模板之间检查，当前模板与证书检查可能使实际时间超过该值。不同 Z3 版本可能选择不同的候选，影响资源用量和 unknown 数量；证书重放和明确的排除结论应分别核对。

时间预算用完而还没有扫描完整个预设族时，可用相同局部预算参数加 `--resume` 继续处理剩余模板；它不重跑已完成的记录。提高局部预算以重试 unknown 时，应使用新实验目录，保留原实验供比较。

验证器重建几何和覆盖条件、重放局部证书，再用 Z3 核验不可满足性；它不调用局部游戏搜索。信任基础仍包括几何代码、检查器、Z3，以及局部到全局的数学组合论证。这不是 Lean 内核证明，也不是 G7 的一般不可守定理。
