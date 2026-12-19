# ConnectPlay

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**ConnectPlay** 研究无限整数方格棋盘 $\mathbb{Z}^2$ 上的无禁手连珠博弈（$k\text{-in-a-row}$，记作 $G(k)$），在同一套规则语义下推进三条相互校验但严格区分证据等级的工作线：

1. **Lean 4 形式化验证**：仅依赖 Lean 4 标准库（零 `sorry`、零自定义公理），形式化无限棋盘上的先手必胜定理与策略盗取上界；
2. **零信任计算证书与组合博弈理论**：围绕尚未解决的 $G(6)$ 与 $G(7)$（重点冲击七子棋后手不败 `WhiteNonLoss(7)`），构建高性能 C++20 / Z3 求解器、独立纯 Python 零信任证书检查器与精确组合引理；
3. **浏览器交互分析台与自研搜索/评估基线**：提供稀疏无限棋盘内核、渐进 MCTS 分析与 Web 可视化棋盘。

## 无限棋盘 $G(k)$ 数学与仓库验证状态总览

| 棋种 $G(k)$ | 理论真值 / 开放状态 | 本仓库验证等级与核心产物 |
| :--- | :--- | :--- |
| $G(1), G(2), G(3)$ | 先手必胜 | **Lean 4 已验证**：`firstWin_two`、`firstWin_three`（显式无限棋盘策略树） |
| $G(4)$ | 先手必胜 | **Lean 4 已验证**：`firstWin_four`（`6×5` 核心 + `12×11` halo、`43,121` 闭包态原生证书提升） |
| 任意 $k \ge 1$ | **后手绝无必胜** | **Lean 4 已验证**：`not_secondWin : ∀ k, ¬ SecondWin (k + 1)`（[StrategyStealing.lean](ConnectPlay/StrategyStealing.lean)） |
| $G(5)$ | 经验认为先手必胜（数学开放） | 独立规则基线与形式化搜索架构探索 |
| $G(6)$ | 数学开放 | 局部防守结构与计算实验框架 |
| **$G(7)$** | **核心主战场：冲击后手必和 `WhiteNonLoss(7)`** | 全平面 `232/240 = 96.67%` 周期构造下界；$\mathbb{Z}^2 \to \mathcal{H}_4^*$ 宽 4 无横缝条带约化；未切割 $4 \times 9$（`32,556` 态）完整策略树；单列 `V7` 区间引理、$g=6$（64 态极小 DFA）间隙衰减与双端口链压缩引理 $P \equiv T$（详见 **[2026-12 阶段里程碑与回归路标](docs/G7_MILESTONE_202612.md)**） |
| $G(8), G(9), \dots$ | 后手必和（Hales–Jewett / Zetters 静态配对） | 仓库含 $G(8)$ 局部证书基线与 `T8` 共享环 `31/32`（$G(8)$）、`32/32`（$G(9)$）对照 |

## $G(7)$ 七子棋后手防守前沿导览

关于 $G(7)$ 目前已锤实的全部正面定理、已严格证伪的四条伪捷径（含 $N \le 48$ 零通信砖块穷举证伪、竖条带硬横切证伪与 PR #46 任意态 `2-QBF` 独立审计），以及留给下一阶段的三大正交突破入口（$N \ge 56$ 横向错缝砖墙单端帽判别 / 环面连续势能 / 端口单向偏序上界 $\preceq$），请直接阅读总纲：

- **[G7 阶段性里程碑与回归路标（2026-12）](docs/G7_MILESTONE_202612.md)**
- [单列 `V7` 相邻区间配对引理（`65,408` 片段穷举复验）](docs/G7_V7_INTERVAL_LEMMA.md)
- [一维 $g=6$ 精确解耦阈值、64 态极小自动机与四列 $2^k$ 脱先定理](docs/G7_GAP.md)
- [双端口链压缩引理 $P \equiv T$ 与两共享格交互实验](docs/G7_TWO_PORTS.md)
- [Kappa / Czifra / Batch-AND C++20 求解器与 $N \le 48$ 零通信切块边界报告](docs/DEFENSE_G7_KAPPA_CZIFRA_FRONTIER_20261217.md)
- [PR #45 独立审计：2-Helly 自由着法限制](docs/AUDIT_PR45_HELLY_FREE_MOVE_LIMITATIONS_20261218.md) 与 [PR #46 独立审计：任意态 2-QBF 四处精确反例](docs/AUDIT_PR46.md)
- [早期周期分块、共享环 `T8`（`15/16`）与宽 12 斜条带轨迹汇总](docs/G7_TRAJECTORY_20261213.md)

基础架构与规范文档：

- [正式规则规范 (`rules-v1`)](docs/RULES.md)
- [Lean 4 形式化说明与公理审计](docs/LEAN.md)
- [搜索证书格式与 Lean 检查边界](docs/CERTIFICATES.md)
- [系统架构](docs/ARCHITECTURE.md) 与 [本地搜索基线](docs/SEARCH.md)

## 快速复现与零信任验证

### 1. Lean 4 定理构建与公理审计

```bash
lake build
lake env lean ConnectPlay/Audit.lean
```

`Audit.lean` 会打印 `firstWin_two`、`firstWin_three`、`firstWin_four` 与 `not_secondWin` 的全部公理依赖，确保源码零 `sorry`、零自定义公理。

### 2. Python 核心测试与 $G(7)$ 组合引理独立检验

需要 Python 3.12+ 与 `uv`：

```bash
uv sync --extra dev --extra web --extra research
.venv/bin/ruff check src tests scripts tools/audit_g7_column.py tools/g7_gap.py tools/g7_two_ports.py
.venv/bin/pytest -q

# 运行 G(7) 单列区间引理、g=6 极小自动机与双端口链压缩独立验证
.venv/bin/python -B tools/audit_g7_column.py
.venv/bin/python -B tools/g7_gap.py
.venv/bin/python -B tools/g7_two_ports.py --holdout
```

### 3. C++20 高性能 Maker–Breaker 证书求解器与防篡改重放

```bash
g++ -O3 -std=c++20 -pthread tools/g7_frontier/fast_czifra_solver.cpp -o /tmp/fast_czifra_solver
.venv/bin/python tools/g7_frontier/test_negative_verifier.py
.venv/bin/python tools/g7_frontier/verify_black_tree.py certificates/defense-g7-kappa-czifra-v1/falsifications/black_proof_10x4_s5.json
```

### 4. 启动本地浏览器交互棋盘

需要 Node.js 24+ 与 `npm`：

```bash
cd frontend && npm ci && npm run build && cd ..
.venv/bin/uvicorn connectplay.web:app --host 127.0.0.1 --port 8000
```

浏览器访问 `http://127.0.0.1:8000`。任何界面展示与研究报告均严格区分三类证据标签：

- **`Lean 已验证`**：由 Lean 4 内核及公理审计检查通过的形式化定理；
- **`计算证书`**：可由独立零信任检查器完整重放的有限策略 DAG 或反例证明树；
- **`模型估计 / 探索实验`**：神经网络、MCTS 或未闭合启发式搜索产生的估计值。

## 开源许可

本项目基于 [MIT License](LICENSE) 开源。
