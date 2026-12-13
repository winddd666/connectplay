# 第四轮：十八格局部结构搜索

日期：2026-09-05。沿用 `rules-v1`：无限整数棋盘、双方每回合一子、四个方向、长连也算获胜。

## 结果与范围

**388 个未决十八格配置全部得到排除结论，没有找到七子后手不败构造。** 初筛排除 302 个，精确局部搜索排除其余 86 个；两阶段互不重复计数，也没有将预算耗尽记作排除。

- 本轮之前检查过的十八格配置共 406 个，其中 18 个已排除，388 个未决。现在这 406 个配置全部排除。
- 累计仍为 1,941 个不同参数配置：确定排除从 659 增至 1,047，未判定从 1,282 降至 894。
- 最小的剩余未决面积为 20 格，共 234 个配置；其他未决项为 24 格 590 个、28 格 20 个、30 格 30 个、32 格 20 个。
- 初筛用时 144.201 秒；精确搜索分两批完成 45 项和 41 项，用时 616.725 秒和 596.418 秒。两阶段合计约 1,357 秒，包含批次内的证书生成与检查，不含额外的独立归档复查。

输入为 `certificates/defense-round3/aggregate.json` 中面积为 18 的 388 个未决配置。其中 360 个是宽 3、6 行的带状块，28 个是宽 6、3 行的带状块；行偏移、铺法相位等参数保持原样。这不是在有限十八格棋盘上估计无限棋盘胜率。

初筛使用上一轮的双格冲突和“两对加三格”冲突约束，不调用局部博弈搜索。388 个配置全部处理完成，302 个排除，86 个需要精确搜索；独立复查全部通过。剩余 86 个中，85 个为宽 3、6 行，1 个为宽 6、3 行。

精确搜索同样开启三目标冲突规则，使用 C++ 局部求解器，86 项全部返回 `excluded_local_games`。没有七子 `candidate`，没有新的 `unknown`。

排除范围仅限声明的周期铺法和块内独立回应方法，不排除所有十八格形状或跨块协同策略，不证明七子棋先手必胜。

## 从局部反例提炼的结构

本轮攻击证书出现了以下六个三格目标，局部点编号为 0 至 17：

```text
{5, 7, 9}, {9, 10, 11}, {7, 11, 14},
{6, 9, 15}, {9, 12, 17}, {15, 16, 17}.
```

证书位置为 `frontier18` 的 `case_index = 0`、`cores[1]`，重放检查 40,077 个局部状态。

这些目标不能同时保护，存在一个短的、无需枚举的证明：

1. 黑先占 9。把剩余相关点分成 A = {5, 7, 10, 11, 14} 和 B = {6, 12, 15, 16, 17}，两组互不相交。
2. 白的第一手最多占到一组，黑选择另一组。若白落在两组之外，任选一组即可。
3. 若选 A，黑占 7，白必须占 5，否则黑完成 {5, 7, 9}。黑再占 11，同时威胁在 10 完成 {9, 10, 11} 和在 14 完成 {7, 11, 14}，白无法兼顾。
4. 若选 B，黑占 15，迫使白占 6；再占 17，同时威胁 12 和 16，理由相同。

更一般地，取 11 个不同的点 x, a, a', b, b', c, d, d', e, e', f。以下六个目标构成同类障碍：

```text
{x,a,a'}, {x,b,b'}, {a,b,c},
{x,d,d'}, {x,e,e'}, {d,e,f}.
```

黑占 x 后，两侧各自化为上一轮的“两对加三格”冲突，白一手不能同时破坏两侧。这里的胜利是完成一个局部目标，不是取得全局七连线。这是对块内安全条件的反例。

### 七点五目标障碍

另一个更小的例子位于 `frontier18` 的 `case_index = 18`、`cores[1]`，重放检查 57,612 个局部状态：

```text
{12,13,14}, {11,13,15}, {9,13,17}, {9,12,15}, {11,14,17}.
```

它只有七个相关点，可以写成以下通式，所有字母代表不同的点：

```text
{x,a,a'}, {x,b,b'}, {x,c,c'}, {a,b,c}, {a',b',c'}.
```

黑先占 x。若白占六个端点之一，通过交换三对点的位置、同时交换全部带撇与不带撇的标签，可以设白占 a。此时仍未被阻断的目标包含双格 {b,b'}、{c,c'} 和三格 {a',b',c'}。黑占 b' 迫使白占 b，再占 c'，同时威胁 c 和 a'。若白第一手落在七点之外，同样选择任意两对和一条三格目标即可获胜。

具体到记录中的例子，x = 13，(a,a') = (12,14)，(b,b') = (15,11)，(c,c') = (9,17)。这个论证处理白方的任意合法回应，不假设对手主动配合形成棋形。

86 项精确搜索共记录 420 个局部攻击核心。其中 15 个核心恰好由五个三格目标构成，7 个符合上述七点五目标通式；其余核心不能据此认定为同一结构。这是核心记录的计数，可能包含重复，不是新增模板数，也不声称这些核心在所有攻击策略中最小。

本轮搜索继续使用原有精确求解器及三目标筛选规则，以上两条新结构仅作为从已验证反例提炼出的数学观察，尚未加入自动筛选器。

## 验证与预算

- 388 项初筛记录、86 项精确搜索记录均已由独立核验命令完整检查，父文件摘要和输入模板一致。精确搜索归档核验返回 `verified: 86`、`completed: true`、`excluded_local_games: 86`。
- 420 个攻击核心的累计重放状态计数为 26,240,363，单个核心最多 209,438；不同核心的状态可能重复。无损压缩归档通过 `gzip -t`，累计统计及剩余未决列表的数量断言通过。
- 编译原有 C++20 精确局部求解器，使用 `-O3 -Wall -Wextra -Werror`，编译通过。
- 21 项相关测试通过，包括与 Python 求解器交叉检查、证书重放和归档读取。
- 同时开启本地求解器及三目标冲突规则后，八子正向对照仍成功，两个七子负向对照排除；三项证书独立复查通过。
- 将七点五目标、十一点六目标两种障碍规范编号，分别放入八格和十二格局部游戏，保留一个无关点。Python 与 C++ 求解结果一致，均不能防守；攻击证书分别重放检查 61 和 183 个状态。一般情形的依据是上面的逐步论证，原十八格实例另有完整攻击证书。
- 精确搜索每次局部请求最多 5,000,000 个状态、120 秒；每个模板最多 100 轮候选修正。达到上限保留为未判定。
- 攻击证书由 Python 检查器重放，覆盖约束由 Z3 重建复查；这些不是 Lean 内核证明。

## 记录与复现

`certificates/defense-round4/frontier18-screen` 保存 388 项筛选结果。`screening.json` 为筛选后不可变的汇总快照，精确搜索从其中读取 86 个十八格未决条目。两个阶段都保存父文件摘要和输入条目，最终汇总按参数去重，不把复查计为新配置。

`frontier18/results.jsonl.gz` 无损保存精确搜索的完整记录和攻击证书，读取与核验工具直接支持压缩格式。`aggregate.json` 为最终累计统计及后续未决列表。

```sh
g++ -O3 -std=c++20 -Wall -Wextra -Werror tools/local_game.cpp -o /tmp/connectplay-local-game-round4
.venv/bin/python tools/search_blocks.py --frontier certificates/defense-round3/aggregate.json --area 18 --triple-forks --output certificates/defense-round4/frontier18-screen --verify --max-rounds 0 --seconds 600
.venv/bin/python tools/verify_blocks.py certificates/defense-round4/frontier18-screen --parent certificates/defense-round3/aggregate.json
.venv/bin/python tools/summarize_blocks.py certificates/defense-round4 --parent certificates/defense-round3/aggregate.json
mv certificates/defense-round4/aggregate.json certificates/defense-round4/screening.json
.venv/bin/python tools/search_blocks.py --frontier certificates/defense-round4/screening.json --area 18 --native /tmp/connectplay-local-game-round4 --triple-forks --output certificates/defense-round4/frontier18 --verify --max-states 5000000 --max-rounds 100 --seconds 600
.venv/bin/python tools/search_blocks.py --frontier certificates/defense-round4/screening.json --area 18 --native /tmp/connectplay-local-game-round4 --triple-forks --output certificates/defense-round4/frontier18 --verify --max-states 5000000 --max-rounds 100 --seconds 600 --resume
.venv/bin/python tools/verify_blocks.py certificates/defense-round4/frontier18 --parent certificates/defense-round4/screening.json
.venv/bin/python tools/summarize_blocks.py certificates/defense-round4 --parent certificates/defense-round3/aggregate.json
```

若批次时间用尽且还有未处理条目，使用同一精确搜索命令加 `--resume`。复现实验请替换为新的输出目录，避免覆盖本轮记录和不可变输入快照。独立验证现有归档不需要重跑搜索。

## 对后续搜索的启发

本轮把剩余十八格配置全部判定，并提炼出可直接解释的五目标、六目标障碍。下一步可先把这些经过论证的规则做成显式、可复查的筛选约束，再处理 234 个二十格未决配置；需要保留八子正向对照。

与此同时应继续检查块内独立防守这一限制是否过强。当前结果给出的是这个构造方法下的失败原因，跨块回应、状态联动及其他铺法仍未覆盖。本轮没有启动二十格搜索，也没有扩展 Lean 证明或神经网络训练。
