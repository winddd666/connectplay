# 残余超图精确求解器与策略 DAG

2026-09-05，本轮实现 `tools/local_game_residual.cpp` 与独立 Python 验证器
`src/connectplay/block_residual.py`。旧 oracle 的 24 格未决问题不需要继续完整
枚举黑白占位历史：新的状态归并在三个本地抽样问题上用不到 24 万个状态完成
求解，且三个防守 DAG 均通过独立检查。这里的局部 `safe` 不代表已经解决完整
七子防守；仍须组合各类局部策略并验证无限棋盘全部胜线覆盖。

## 状态为什么充分

给定原始目标族 `T`、黑子集合 `B`、白子集合 `W`：

1. 白子已经击中的目标永远不能被黑方完成，可以删去。
2. 未被白子击中的目标 `t` 只需记录 `t - B`，即黑方还必须占领的空格。
3. 若残余目标 `a` 包含于 `b`，完成 `b` 必定已经完成 `a`；而白子击中 `a`
   也会击中 `b`。因此任何后续局面中 `b` 都不增加目标，可以删去。
4. 空的残余目标表示黑方已经获胜；没有残余目标表示白方已经阻断所有目标。

保留的超图顶点都是空格。程序把顶点按原标签顺序重标为 `0..v-1`，同时保留
**准确的空格总数 `e`**。因此有 `e-v` 个空格不再属于任何目标，它们仍是合法
落点。落在那里保持超图不变，但将 `e` 减一，不能因为它们“无关”而删掉回合。
初始棋盘大小为偶数，所以 `e` 偶数时轮到黑方、奇数时轮到白方。

这给出充分状态 `(e, residual_edges)`。对有效顶点落子后，黑方从每个残余目标
删去该顶点，白方删去所有包含该顶点的残余目标，然后重新约简和标号。两个状态
若具有相同表示，其完整未来博弈同构。所有不同的无关空格有相同后继，只需检查
一个代表，且精确数量仍通过 `e` 保留。

C++ 搜索还合并了具有相同目标 incidence 的顶点：互换两个这样的顶点是超图
的自同构。哈希表使用完整状态相等比较解决碰撞，并不把哈希值当成证明。
标签压缩不是完整超图同构归一化，只合并一部分等价局面；这影响性能，不影响正确性。

## 两条独立的证书路径

输入仍是逐行 `size state_budget certificate_flag target_count target_masks...`。

- `certificate_flag=0`：仅求解。
- `certificate_flag=1`：保留旧协议，输出原棋盘 `(black, white, move)` choices，
  由原有 `replay_local` 对所有对手落点逐一重放。
- `certificate_flag=2`：输出 `certificate_format="residual-hypergraph-v1"` 和
  `residual_choices`，每行是 `[empty_count, sorted_dense_edges, move]`。
  `move=-1` 表示使用一个不在残余目标中的空格。

第二种证书会重复记录大量已经等价的落子历史。第三种证书只记录策略方在不同
残余状态中的选点，是一个深度至多为棋盘大小的 DAG。

Python 的 `replay_residual` 从外部给定的原目标族重新计算根状态，并验证证书绑定的
棋盘大小、目标族与胜方。它用集合包含、集合差和独立的顶点标号实现后继计算。
对策略方检查证书中选择的合法行动，对非策略方则**枚举每一个有效顶点**，包括
incidence 相同的顶点；只把完全不在目标中的空格归为一个代表。它不调用 C++，
也不使用搜索中的威胁剪枝或 twin 剪枝。空格数量每步严格下降，故不存在循环或
有限深度截断的歧义。重复、缺失、不可达、非规范或非法的策略行均被拒绝。

```python
from pathlib import Path
from connectplay.block_residual import ResidualLocalGame, replay_residual

game = ResidualLocalGame(24, targets, max_states=5_000_000,
                         binary=Path('/tmp/connectplay-local-residual-v2'))
safe = game.safe()
proof = game.certificate(safe)
checked_states = replay_residual(24, targets, proof, safe)
```

`proof` 是含有 `format`、`size`、`targets`、`defender`、`choices` 的字典；旧原坐标
证书仍然是列表。`ResidualLocalGame` 继承原 native 适配器，因此构造参数、时间
上限和 `visited` 统计兼容。达到状态或时间上限仍返回 `unknown`，绝不作为胜负结论。
搜索状态计数与证书 DAG 节点数不同；两者各自受到输入 `state_budget` 限制。

## 本地核验结果

全部结果指向 `certificates/defense-joint-v1/next-local-frontier.json` 中的零基位置，
不是其中 `refinement_index` 字段。旧 30M 状态批次在这三题上均未决。

| 前沿位置 | 新搜索状态 | 仅求解秒数 | DAG 生成秒数 | DAG 策略行 | 独立检查状态 | gzip 字节 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 188,304 | 0.600 | 1.697 | 158,649 | 184,978 | 943,155 |
| 2 | 133,828 | 0.381 | 1.314 | 115,276 | 134,513 | 658,731 |
| 12 | 218,510 | 0.729 | 1.982 | 185,760 | 217,108 | 1,110,654 |

三个结果都是 `safe`。展开 DAG 需要补查搜索因 twin 对称等原因未访问的一些状态，
所以其搜索状态分别增至 200,827、142,806、237,042。独立检查加 gzip 写入分别耗时
21.429、15.994、24.487 秒。这里是同一台本地机器上的单次测量，状态定义与旧版不同，
不据此声称普遍固定倍数的性能提升。

位置 0 还生成了旧格式证书：10,500,594 条原坐标 choices，`replay_local` 独立
检查 4,313,518 个原坐标状态通过。生成及 JSON 解析耗时 45.837 秒，连同重放共
304.386 秒。这条路径完全没有采用残余 DAG 检查器。

`tests/test_block_residual.py` 的六项测试在 21.28 秒内通过：

- 全部 32,768 个四格目标族，与 Python `LocalGame` 比较胜负并逐一验证 DAG。
- 对 1,024 种四格二元/三元目标族，检查全部合法轮次的中间占位状态，共 35,840 例。
- 72 个六至十二格的随机目标族，同时比较胜负、检查 DAG 及旧原坐标证书。
- 显式验证无关空格对应的对手分支不能遗漏，目标/胜方/落点/重复等篡改必须拒绝，
  零状态预算必须保持未决。

测试使用 C++ undefined-behavior sanitizer，相关 Python 文件通过 Ruff。
复现命令为 `.venv/bin/python -m pytest tests/test_block_residual.py -q`。

## 产物与后续

`certificates/defense-residual-v1/` 保留三份独立通过的 DAG 证书、该阶段源码快照及
`local-checks.json` 的 SHA256 清单。静态二进制可用下式重建：

```sh
g++ -O3 -std=c++20 -Wall -Wextra -Werror -static \
  tools/local_game_residual.cpp -o /tmp/connectplay-local-residual-v2
```

阶段 C++ 源 SHA256 为
`a63c849241dff2ed3377ec761a6418d7542f503c8133bfff17583fc8f1715a2b`，静态二进制为
`8a99c3186a787c72147b38934551e856aad91e90409c07b6c42a79f845794b6c`。

下一步最直接的用途是让自由目标重分配搜索尝试更广的 24 格目标族，并把残余 DAG
接入现有攻击/防守证书验证流程。程序没有利用独立分量策略分解，也没有完成任意
超图的同构归一化，因此仍有算法改进空间。任何更大规模发现仍必须通过独立局部
证书和完整周期几何覆盖核验后，才能升级为完整防守结论。

## 同日扩展：支持 26 至 32 格

后续阶段把残余 oracle 和独立检查器扩展到最多 32 格，静态二进制另存为
`/tmp/connectplay-local-residual-v3`，上面的 v2 二进制和源码快照保持不变。
新增 `ResidualLocalGame` 构造器保留原有参数和进程/超时实现，同时接受 32 格；
旧 `NativeLocalGame` 的 24 格上限没有改变。

边界处理包括：32 格 `full` 掩码单独构造，顶点翻译数组扩至 32，所有输入目标
先用 `from_chars` 读入 64 位整数并按棋盘范围校验，避免移位 32 位、截断溢出或
有符号字符串向无符号数回绕。原坐标证书的 `black`、`white` 各占 32 位，其组合
键仍精确占用 64 位。

扩展后 12 项测试在 19.04 秒内通过，包括原来所有对照及新增：

- 26、28、30、32 格中各六个具有明确配对防守、立即胜或二重威胁的稀疏目标族；
  24 份 DAG 均独立重放。
- 第 31 位黑子/白子、完整 `2**32-1` 目标、两个相隔最远的二格目标的原坐标
  证书重放，覆盖 64 位占位组合键的最高位。
- 拒绝 `2**32`、负数、极端负数字符串、超出 64 位的数字和带尾随字符的目标；
  继续拒绝 34 格，且旧 native 适配器继续拒绝 32 格。

该阶段的证书、源码及哈希清单保存在 `certificates/defense-residual-32-v1/`。
阶段 C++ 源 SHA256 为
`96e15af4fe8229a8deb126fab39913d5deea8c8a74e27982b211f76c4069bae8`，v3 静态二进制为
`04e2a6a7b7b2f15587117676a72c6c4e53966f84fba347ea3cbebed5dfeabc69`。
这只打开更大局部问题的精确求解路径，不预先声明此前 28/30/32 格未决几何问题的结论。
