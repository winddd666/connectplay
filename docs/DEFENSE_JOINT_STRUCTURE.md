本轮结构研究解决了上一轮全部 13 个未决局部问题，并另外得到了 15 种经完整证书核验的联合防守目标族。它们还没有提高七子全局覆盖；新的联合策略单独替换基线时均为 166/192，原基线为 176/192。

所有实验产物位于 `certificates/defense-joint-v2/structure/`。本支线使用本地 CPU，最多同时运行 7 个工作进程；没有另外启动服务器任务。本目录中的算法、映射和证书只处理声明的有限局部游戏，不能据此推断七子问题已解决或不可解。

上一轮的 13 个局部问题按二十四格目标超图的精确同构分为 7 类。同构程序共同细化两张关联图的颜色，必要时逐个指定格子映射，并在接受时检查完整目标集合的重标号。所有 13 题都可以在原始两个十二格块内分别应答：跨块新目标选取其中一个半块内的子目标，两个半块分别执行经 `replay_local` 重放的策略即可。7 个代表的搜索与验证各约 0.17–0.22 秒；原始坐标的 13 份标准组合证书也全部通过既有 `verify_defense`。

这一步主要解决了证明表示和求解效率问题。13 份证书包含 26 个十二格子策略，其中 23 个目标族与上一轮 37 种策略库在原始半块坐标中完全相同；另外 3 个实例涉及两种新的坐标排列，但抽象超图仍与旧库已有策略同构。它们不能被宣传为新的普遍跨块防守能力。`library-relation.json` 保留了精确匹配、同构映射及旧库来源哈希。

可直接复用的接口是：

```python
from connectplay.joint_structure import static_split_defense

cache = {}
certificate = static_split_defense(
    24, targets, game_factory=small_game_factory,
    cache=cache, max_states=100_000, seconds=0.25,
)
```

成功返回标准组合证书，声明了各子策略实际保护的较小目标。返回 `None` 或抛出 `SearchLimit` 都应转交完整求解器。共享缓存只保存已重放的正证书或精确的子游戏负判定，不保存超时结果或带有旧截止时间的求解器。

随后同时交换两个缺口任务：在 `case-02`、`case-03`、`case-08`、`case-09` 的每个块类型中，增加恰好两个上一轮声明的缺口交集，删除零至四个继承的二格任务，保留所有更长的继承任务。去重后得到 656 个目标族、1,312 个几何出现；按精确同构划分为 417 类。

| 最终结果 | 同构代表 | 原始目标族 |
| --- | ---: | ---: |
| 已重放 Maker 攻击，局部不可守 | 266 | 394 |
| 原始十二格分块策略可守 | 136 | 244 |
| 联合策略可守，固定分块的目标归属方式已被排除 | 15 | 18 |
| 未决 | 0 | 0 |

15 个联合代表的完整残余 DAG 防守证明已全部独立重放，累计检查 5,528,049 个状态。前三份位于 `cooperative-residual-proofs/`，其余十二份位于 `remaining-cooperative-proofs/`。后者共用 7 个 CPU 工作进程，生成与重放整批用时 126.31 秒。`cooperative-library.json.gz` 已将全部 15 份合并为 `connectplay-local-defense-pool-v1`、`size: 24`、`certificates` 列表；`sources` 逐项保存原始证明路径和 SHA256。

同时，为“固定分块失败”也生成了独立反证。每题只有 2 或 4 种可行目标归属方式；对每一种方式，至少一个十二格子游戏附有可重放的 Maker 攻击。15 题共 48 种分配、1,005 个攻击检查状态，整个 `cooperative-static-refutations.json.gz` 只有 1,982 字节。检查器重新从集合交集枚举分配，再检查各攻击只使用被分给该半块的目标。它排除了预先固定目标归属的独立分块策略族，并没有证明所有同半块应答规则都不可能，也没有证明必须在某一步跨块应答。

一个具体例子是 `double-gap-frontier.json` 的第 37 题：保留两个块的长任务，删除第一半块的 `{1,4}`、`{7,10}` 两个旧任务，新增 `{4,8,12}` 和 `{6,8,14,18}` 两个跨块缺口目标。原始十二格分配的两种方式都不可守，而完整二十四格游戏可守。此题及第 86、118 题在“至多两个回合后、交换至多一格再独立分块”的受限策略搜索中仍未找到解；该失败也仅限于这个明确的结构族。它们的残余 DAG 正证明已经核验。

这些联合目标族单独换入相应几何，都是补回 2 个胜线类、丢掉 12 个胜线类，覆盖由 176/192 变为 166/192。因此，15 份策略的下一用途是与其他已证策略在更大周期上重组，或作为继续增加可守任务的起点；局部可守本身不是全局覆盖提升。覆盖的分母枚举的是周期内胜线代表，不是胜率。

另一条短交叉配对支线测试了 176 个目标族：加入真实几何中的一个跨半块二格交集，先删除所有与它冲突的旧二格任务，再删除至多两个与端点相交的旧任务。这些目标族按同构分为 62 类，全部已有完整 Maker 攻击证书，合计 4,487 个检查状态。`cross-pair-attacks.json.gz` 保存攻击与映射。这个有限负结果促使搜索转向上述两个较长缺口的联合交换。

`src/connectplay/joint_structure.py` 实现精确同构、静态配对、条件应答后偶数分区、静态分块快速前置及静态分块反证；`tools/analyze_joint_structure.py` 提供批次入口。9 个测试通过，包括与独立 SMT 的静态配对对照、与完整小棋盘游戏对照、跨半块条件应答的正证书、缓存和证书篡改拒绝测试。Ruff 与 `git diff --check` 通过。

主要可交接文件：

- `split-depth1-swaps0/component-frontier.json.gz`：旧 13 题的标准组合证书及更强的已保护子目标。
- `cooperative-library.json.gz`：新增 15 个联合策略的标准二十四格库。
- `double-gap-static-library.json.gz`：136 个静态正代表按实际保护目标去重后的 130 份组合策略，供重组复用。
- `cooperative-verified-index.json`：全部联合证明的源哈希、编号及检查状态计数。
- `cooperative-static-refutations.json.gz`：15 题固定十二格分配族的完整反证。
- `double-gap-frontier.json`、`double-gap-screen/`：双任务交换的精确范围、原始筛选结果和全部见证。原筛选结果中的 `safe_oracle_candidate` 是历史状态，后续 15 份完整正证明已将其全部解决。
- `integrity-audit.json`：合并库与已重放原始证明逐项相等、目标绑定相等，以及全部 656 个原始问题的格子双射复查。
- `manifest.json`、`structure-source.tar.gz`：最终源代码、二进制和产物哈希，以及本支线代码与说明快照。

一个标准批次调用例子：

```sh
.venv/bin/python tools/analyze_joint_structure.py FRONTIER NEW_OUTPUT \
  --native SMALL_GAME_BINARY --screen-residual RESIDUAL_GAME_BINARY \
  --prove-safe --workers 7 --seconds 120 --max-states 5000000
```

输出目录必须是新目录。`--screen-residual` 不搭配 `--prove-safe` 时，完整求解器的正判定只是待证明候选，不能作为已认证防守使用。
