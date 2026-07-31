# Lean 形式化

Lean 工程固定使用 `lean-toolchain` 中声明的 Lean 4 版本，只依赖 Lean 自带的
`Std`，不依赖 Mathlib。

## 当前已验证结论

```lean
ConnectPlay.firstWin_two : FirstWin 2
ConnectPlay.firstWin_three : FirstWin 3
ConnectPlay.firstWin_four : FirstWin 4
```

两个证明都对应 `rules-v1` 的无限整数棋盘。`G(2)` 中黑方先走原点；对白方任意合法落点，若东邻
被占则走西邻，否则走东邻。两个候选点不可能同时被白方的一枚棋子占据，因此黑方
第三手结束时必有横向二连。

`G(3)` 中黑方先取得一对相邻棋子，并保证两端为空；白方第二枚棋子最多封住一端，
黑方在另一端完成三连。策略根据白方第一手在水平与竖直方案之间切换，白方坐标仍是
无限整数棋盘上的全称量化变量。

`WinningStrategy` 是一个良基策略树：黑方节点给出一个合法落点，白方节点必须覆盖
无限棋盘上的每一个合法落点，叶节点携带实际胜线。它不把有限观察窗口或候选点集合
引入规则语义。

`G(4)` 使用 `6 x 5` 核心区、`12 x 11` halo 和深度 5 搜索证书。Lean 不展开手写
43,408 个决策分支，而是原生计算检查 43,121 个白方闭包状态，再通过通用几何引理、
规则可靠性引理和以黑子数为度量的良基递归构造 `WinningStrategy 4 .black`。核心外的
任意白方落子由 `outsideCount` 统一覆盖，因此最终定理仍量化无限整数棋盘上的全部合法点。

## 构建与审计

```bash
lake build
lake env lean ConnectPlay/Audit.lean
```

第二条命令应报告：

```text
'ConnectPlay.firstWin_two' depends on axioms: [propext, Quot.sound]
'ConnectPlay.firstWin_three' depends on axioms: [propext, Quot.sound]
'ConnectPlay.firstWin_four' depends on axioms: [propext, Classical.choice,
 Quot.sound, ConnectPlay.FourCertificate.checks._native.native_decide.ax_1_1]
```

`propext` 与 `Quot.sound` 都是 Lean 标准库使用的基础公理。项目 Lean 源码不得包含
`sorry`、`admit` 或自定义 `axiom` 声明。`G(4)` 的最后一个依赖由 `native_decide`
自动生成，表示具体 4.5 MB 证书通过 Lean 原生可执行检查器；因此它额外信任 Lean 的
原生编译器和运行时，而不是让内核解释器逐步归约整个证书。公理审计会明确保留这一区别。

## 文件边界

- `ConnectPlay/Rules.lean`：点、方向、玩家、胜线和状态转移；
- `ConnectPlay/Strategy.lean`：有限必胜策略树及 `FirstWin`/`SecondWin`；
- `ConnectPlay/TwoInRow.lean`：`G(2)` 的显式策略与证明；
- `ConnectPlay/ThreeInRow.lean`：`G(3)` 的显式策略与证明；
- `ConnectPlay/FourInRowModel.lean`：`G(4)` 位板模型、证书解析与局部闭包检查器；
- `ConnectPlay/FourInRowGeometry.lean`：有限 halo 与无限棋盘规则之间的几何对应；
- `ConnectPlay/FourInRowSoundness.lean`：闭包响应、进度和有限策略树构造；
- `ConnectPlay/FourInRow.lean`：已检查证书到公开 `firstWin_four` 定理的连接；
- `ConnectPlay/Audit.lean`：已发布定理的公理依赖审计。

更大的搜索树采用生成证书再由 Lean 检查的路线，见[搜索证书说明](CERTIFICATES.md)。
