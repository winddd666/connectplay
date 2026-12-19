# ConnectPlay

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Lean 4](https://img.shields.io/badge/Lean%204-Std%20Only%20%7C%20Zero%20Sorry-4B6EAF.svg)](ConnectPlay/Audit.lean)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB.svg)](pyproject.toml)

**ConnectPlay** 研究无限整数方格棋盘 $\mathbb{Z}^2$ 上的无禁手连珠博弈（$k\text{-in-a-row}$，记作 $G(k)$），在同一套精确规则语义（[`rules-v1`](docs/RULES.md)）下协同推进三条相互校验但严格隔离证据等级的工作线：

1. **Lean 4 形式化定理（`ConnectPlay/`）**：仅依赖 Lean 4 标准库（零 `sorry`、零自定义公理），形式化无限棋盘上的先手必胜策略与策略盗取上界；
2. **零信任计算证书与组合博弈理论（`tools/`、`certificates/`）**：围绕尚未解决的 $G(6)$ 与 $G(7)$（重点冲击七子棋后手不败猜想 `WhiteNonLoss(7)`），构建 C++20 / Z3 精确求解器、独立纯 Python 零信任证书检查器与局部可替换性引理；
3. **浏览器交互分析台与搜索基线（`src/connectplay/`、`frontend/`）**：提供稀疏无限棋盘规则内核、Zetters 经典配对对照、渐进 MCTS 分析与可视化 Web 棋盘。

## 无限棋盘 $G(k)$ 数学版图与本仓库状态

在无界棋盘 $\mathbb{Z}^2$ 上，黑先白后轮流落子，率先在横、竖、正斜、反斜四个方向之一连成 $k$ 子者获胜。已知 $k \le 4$ 先手必胜，$k \ge 8$ 由 Zetters (1980) 静态二元配对给出后手必和，而 $k \in \{5, 6, 7\}$ 仍是组合博弈论中的经典开放区间：

| 棋种 $G(k)$ | 理论真值 / 开放状态 | 本仓库验证等级与核心实现 |
| :--- | :--- | :--- |
| $G(1), G(2), G(3)$ | 先手必胜 | **Lean 4 已验证**：`firstWin_two`、`firstWin_three`（全平面显式策略树） |
| $G(4)$ | 先手必胜 | **Lean 4 已验证**：`firstWin_four`（`6×5` 核心 + `12×11` halo，`43,121` 闭包态证书提升至整个 $\mathbb{Z}^2$，见 [FourInRow.lean](ConnectPlay/FourInRow.lean)） |
| 任意 $k \ge 1$ | **后手绝无必胜** | **Lean 4 已验证**：`not_secondWin : ∀ k, ¬ SecondWin (k + 1)`（策略盗取定理，见 [StrategyStealing.lean](ConnectPlay/StrategyStealing.lean)） |
| $G(5)$ | 经验认为先手必胜（$\mathbb{Z}^2$ 开放；$15\times 15$ 由 Allis 1994 解决） | 无限棋盘规则基线与形式化搜索架构探索 |
| $G(6)$ | 数学开放 | 局部防守结构与计算实验框架 |
| **$G(7)$** | **核心前沿：冲击后手必和 `WhiteNonLoss(7)`** | 全平面 `232/240 = 96.67%` 周期覆盖下界；$\mathbb{Z}^2 \to \mathcal{H}_4^*$ 宽 4 无横缝条带约化；单列区间引理、$g=6$（64 态极小 DFA）衰减定理、双端口链压缩引理 $P \equiv T$ 及 $N \le 48$ 零通信切块穷举证伪（详见 **[G7 阶段里程碑与回归路标](docs/G7_MILESTONE_202612.md)**） |
| $G(8), G(9), \dots$ | 后手必和（Zetters 1980 / Pluhár 2002 静态配对） | Python 参考实现 [`zetters.py`](src/connectplay/zetters.py)、$G(8)$ 局部证书与 `T8` 共享环对照（$G(8)$ 达 `31/32`，$G(9)$ 达 `32/32`） |

## $G(7)$ 七子棋后手不败研究脉络

围绕 `WhiteNonLoss(7)`，仓库沉淀了完整的正面定理、可重放机器证书与严格证伪的不可能边界（总览见 **[docs/G7_MILESTONE_202612.md](docs/G7_MILESTONE_202612.md)**）：

### 1. 已确立的组合定理与构造性下界

- **周期分块下界与宽 4 无横缝条带约化（$\mathbb{Z}^2 \to \mathcal{H}_4^*$）**：8 格双中心共享环 `T8` 将单块周期覆盖推至 `15/16`，大面积联合证书进一步将全平面覆盖推至 `232/240 = 96.67%`（[G7_TRAJECTORY_20261213.md](docs/G7_TRAJECTORY_20261213.md)）。按 4 列一束竖切 $\mathbb{Z}^2$ 后，任意横/斜七连在相邻两束中必有一侧占 $\ge 4$ 格（$3+3=6<7$），将全平面防守严格约化到单一 $4 \times \infty$ 条带超图 $\mathcal{H}_4^*$（仅含竖向 `V7` 与横/斜四格边 $E_4$，渐近 Erdős–Selfridge 密度 $7/128 \approx 0.05469$）。
- **无限子模型与有限视界证书**：去竖线三方向无限模型 `NoV (4×∞)`、`45°` 斜向无限开放条带 `W = 7..14` 与直向无限开放条带 `W = 7..12` 均已给出 100% 周期必和证书；未切割 $\mathcal{H}_4^*|_{4 \times 9}$ 完成全部 `32,556` 态完整策略回放，单端开放 `(4, 9, *)` 36/36 首手轨道及边界自由子护盾（额外让黑 1–2 子仍白胜）均零信任通过（[DEFENSE_G7_KAPPA_CZIFRA_FRONTIER_20261217.md](docs/DEFENSE_G7_KAPPA_CZIFRA_FRONTIER_20261217.md)）。
- **单列 `V7` 相邻区间配对引理（[G7_V7_INTERVAL_LEMMA.md](docs/G7_V7_INTERVAL_LEMMA.md)）**：证明一维区间超图上“白可守 $\iff$ 不相交二元配对覆盖 $\iff$ 相邻空格配对覆盖”并由紧致性推广到无限单列，经长度 $7..15$ 全部 `65,408` 个无白片段穷举零误差核验，同时定位出长度 15 的最小隐藏双杀段（空格 `{1,2,7,8,9}`）。
- **一维精确解耦阈值 $g = 6$、64 态极小自动机与四列 $2^k$ 脱先定理（[G7_GAP.md](docs/G7_GAP.md)）**：证明单列两活跃区相隔 $g \ge 6$ 个空格时完全解耦（$g = 5$ 存在精确反例 `W X.XXXX ..... XXXX.X W`），构造出 **64 态极小 DFA**（后缀行为类随末尾 $0..6$ 个空格严格衰减为 `61 -> 26 -> 11 -> 7 -> 3 -> 2 -> 1`），并证明 4 列 $\mathcal{H}_4^*$ 上相距 $\ge 2^k$ 空行的两个 $k$ 步可守残局在黑方任意来回脱先下联合仍可守 $k$ 步。
- **双端口链压缩引理与单向偏序顶元（[G7_TWO_PORTS.md](docs/G7_TWO_PORTS.md)）**：$4 \times 10$ 反例证明 9 种静态端口占用不足以预测耦合胜负；严格证明链压缩替换律 $P = \{\{a,x,c\},\{b,y,c\}\} \equiv T = \{\{a,b,z\}\}$ 对任意外部博弈 $G$ 保胜负，并记录 $H=15$ 菱形环境分裂（14 类 $\to$ 15 类）与普遍 $k$-端口偏序支配上界 $M \preceq U_k$。

### 2. 已严格证伪的不可能边界与未决核心问题

- **已封口死路**：① 静态二元配对（LP 对偶与宽 12 全部 `51,825` 模型不可行）；② 面积 $N \le 48$ 的一切零通信有限二维切块（含 Pluhár `8×4`、`10×4`、`11×4`、`12×4`、宽 4 交错缝全部 343 种切法、453 种 $D_4$ 晶格 $N \le 45$ 瓦片）均已导出精确黑胜树；③ 宽 4 竖条带固定横切或动态砌墙；④ 脱先清旧岛（等价让先 1 子命题升级）；⑤ 全局任意态 `2-QBF` 归纳黑名单补丁螺旋（[AUDIT_PR46.md](docs/AUDIT_PR46.md)）。
- **三大开放突破入口**：
  1. **$N \ge 56$ 横向错缝静态大砖墙判别**：幸存于 `survivors/` 的 `14×4 s=4`（$N=56$）与 `16×4 s=4`（$N=64$）单端仅带 `(s2=1, s3=2)` 极轻边界税，其单端帽半砖生死判别可直接裁决大尺寸零通信切格是否可行；
  2. **无边界环面连续/混合势能**：在 $\mathbb{Z}_4 \times \mathbb{Z}_{24}$ 上寻找抵御对抗 `df-pn` 的局部耦合加权 Erdős–Selfridge 势函数；
  3. **异步安全博弈与端口单向偏序上界（$\preceq$）**：结合常数间隙信息阻尼与小规模局部策略 DAG 证书压住跨缝通信带宽。

## 仓库目录结构

```text
ConnectPlay/        Lean 4 形式化源码（规则语义、G(2)..G(4) 必胜证明、策略盗取定理与公理审计）
src/connectplay/    Python 核心库（稀疏无限棋盘、MCTS 搜索、Zetters 配对、周期分块与 FastAPI 后端）
tools/              C++20 / Python / Z3 研究求解器与独立零信任验证脚本（含 tools/g7_frontier/）
certificates/       按轮次归档的可重放策略证书、反例攻击树与 SHA-256 审计清单
tests/              Pytest 自动化回归测试与零信任交叉校验套件
frontend/           TypeScript + Vite 浏览器交互棋盘前端
docs/               规则规范、架构说明、数学证明文档与独立审计报告
```

## 快速开始与零信任复现

### 1. Lean 4 形式化构建与公理审计

```bash
lake build
lake env lean ConnectPlay/Audit.lean
```

`Audit.lean` 会逐项打印 `firstWin_two`、`firstWin_three`、`firstWin_four` 与 `not_secondWin` 的公理依赖（仅含 Lean 标准公理及 `G(4)` 证书的 `native_decide`，零 `sorry`、零自定义 `axiom`；详见 [docs/LEAN.md](docs/LEAN.md)）。

### 2. Python 测试套件与 $G(7)$ 组合引理独立复验

需要 Python 3.12+ 与 `uv`：

```bash
uv sync --extra dev --extra web --extra research
.venv/bin/ruff check src tests scripts tools/audit_g7_column.py tools/g7_gap.py tools/g7_two_ports.py
.venv/bin/pytest -q

# 独立复验单列区间引理（65,408 片段）、g=6 极小自动机（64 态）与双端口链压缩引理
.venv/bin/python -B tools/audit_g7_column.py
.venv/bin/python -B tools/g7_gap.py
.venv/bin/python -B tools/g7_two_ports.py --holdout
```

### 3. C++20 Maker–Breaker 证书求解器与反例树重放

```bash
g++ -O3 -std=c++20 -pthread tools/g7_frontier/fast_czifra_solver.cpp -o /tmp/fast_czifra_solver
.venv/bin/python tools/g7_frontier/test_negative_verifier.py
.venv/bin/python tools/g7_frontier/verify_black_tree.py certificates/defense-g7-kappa-czifra-v1/falsifications/black_proof_10x4_s5.json
```

### 4. 启动本地浏览器可视化棋盘

需要 Node.js 24+ 与 `npm`：

```bash
cd frontend && npm ci && npm run build && cd ..
.venv/bin/uvicorn connectplay.web:app --host 127.0.0.1 --port 8000
```

浏览器访问 `http://127.0.0.1:8000`（更多说明见 [系统架构](docs/ARCHITECTURE.md)、[搜索基线](docs/SEARCH.md) 与 [证书规范](docs/CERTIFICATES.md)）。仓库内一切界面与文档严格区分三档证据标签：

- **`Lean 已验证`**：经 Lean 4 内核与公理审计检查通过的形式化定理；
- **`计算证书`**：可由独立零信任检查器完整重放的有限策略 DAG 或反例攻击树；
- **`模型估计 / 探索实验`**：MCTS、神经网络或未闭合启发式搜索产生的参考结果。

## 开源许可

本项目基于 [MIT License](LICENSE) 开源。
