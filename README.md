# ConnectPlay

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Lean 4](https://img.shields.io/badge/Lean%204-not__secondWin%20%7C%20G(2)..G(4)-4B6EAF.svg)](ConnectPlay/Audit.lean)

**这是一个尝试证明无限棋盘七子棋（7-in-a-row）后手必和，但最终未能完成证明的研究仓库。**

在无限整数方格棋盘 $`\mathbb{Z}^2`$ 的标准无禁手规则（[`rules-v1`](docs/RULES.md)）下，黑先白后轮流落子，率先在横、竖、正斜、反斜四个方向之一连成 $`k`$ 子者获胜。由策略盗取定理（本仓库已用 Lean 4 严格形式化：[`not_secondWin`](ConnectPlay/StrategyStealing.lean)），对任意 $`k \ge 1`$ 后手都不存在必胜策略；因此七子棋（$`G(7)`$）后手的最优可能结论就是**后手必和（不败，`WhiteNonLoss(7)`）**。在经典文献中，$`k \le 4`$ 先手必胜，$`k \ge 8`$ 已由 Zetters (1980) 通过静态二元配对证明后手必和，唯独 $`k \in \{5, 6, 7\}`$ 至今悬而未决。

我们围绕 `WhiteNonLoss(7)` 进行了多轮组合构造与大规模零信任计算搜索，推进到了全平面 `96.67%` 周期覆盖与宽 4 无横缝无限条带上的若干精确局部定理，但在最后的全局异步闭合上撞上了结构性壁垒，目前暂时搁置。本仓库原原本本地封存了**所有经零信任复验的正面定理与机器证书**、**每一条失败路线的精确反例**，以及**尚未封死的残余线索**，供后来者（或未来的我们自己）接力，免于重踩同一批死胡同。

完整的阶段复盘与重启路线图见：**[G7 阶段性里程碑与回归路标（2026-12）](docs/G7_MILESTONE_202612.md)**。

## 一、我们推进到了哪里（已严格证成的正面结果）

仓库严守证据分级：任何写入正面清单的结论，均具备完整的数学证明或可由独立纯 Python 检查器零信任重放的计算证书。

| 模块 | 已确立结论 | 文档与验证入口 |
| :--- | :--- | :--- |
| 全平面周期覆盖下界 | 8 格双中心共享环 `T8` 达到单块周期覆盖 `15/16`；大面积周期联合策略将全平面七连覆盖推至 **`232/240 = 96.67%`**（始终差最后 `3.33%` 无法在有限小块内闭合） | [G7_SHARED_RING.md](docs/G7_SHARED_RING.md)、[G7_TRAJECTORY_20261213.md](docs/G7_TRAJECTORY_20261213.md) |
| 宽 4 无横缝条带约化 | 将 $`\mathbb{Z}^2`$ 按 4 列一束竖切，任意横/斜七连在相邻两束内必有一侧占 $`\ge 4`$ 格（$`3 + 3 = 6 < 7`$）；守住单一 $`4 \times \infty`$ 条带超图 $`\mathcal{H}_4^*`$（竖向 7 格边 `V7` + 横/斜 4 格边 $`E_4`$，渐近势密度 $`7/128 \approx 0.05469`$）即可给出全平面后手必和 | [DEFENSE_G7_KAPPA_CZIFRA_FRONTIER_20261217.md](docs/DEFENSE_G7_KAPPA_CZIFRA_FRONTIER_20261217.md) |
| 紧邻子模型与有限段精确解 | 去竖线三方向无限平面 `NoV (4×∞)`、`45°` 斜向无限开放条带 `W = 7..14`、直向无限开放条带 `W = 7..12` 全部 100% 周期必和；未切割 $`\mathcal{H}_4^*`$ 在 $`4 \times 9`$ 上的全部 `32,556` 态策略树、单端开放 `(4, 9, *)` 36/36 首手轨道及边界自由子护盾（额外白送黑 1–2 子仍白胜）全部零信任通过 | `certificates/defense-g7-kappa-czifra-v1/`、`tools/g7_frontier/` |
| 单列 `V7` 相邻区间配对引理 | 证明一维区间超图上“白可守 $`\iff`$ 不相交二元配对覆盖 $`\iff`$ 相邻空格配对覆盖”并由紧致性推广至无限单列；经长度 `7..15` 全部 `65,408` 个无白片段穷举零误差复验，并抓出长度 15 的最小隐藏双杀段（空格 `{1,2,7,8,9}`） | [G7_V7_INTERVAL_LEMMA.md](docs/G7_V7_INTERVAL_LEMMA.md)、`tools/audit_g7_column.py` |
| 一维 $`g = 6`$ 解耦阈值与 64 态极小自动机 | 证明单列两活跃区相隔 $`g \ge 6`$ 个空格时完全解耦（$`g = 5`$ 存在反例 `W X.XXXX ..... XXXX.X W`）；构造出 **64 态极小 DFA**（后缀行为类随末尾 `0..6` 个空格严格衰减为 `61 -> 26 -> 11 -> 7 -> 3 -> 2 -> 1`），并证明 4 列 $`\mathcal{H}_4^*`$ 上相距 $`\ge 2^k`$ 空行的两个 $`k`$ 步可守残局在黑方任意来回脱先下联合仍可守 $`k`$ 步 | [G7_GAP.md](docs/G7_GAP.md)、`tools/g7_gap.py` |
| 双端口链压缩引理 | $`4 \times 10`$ 反例证明 9 种静态端口占用真值表不足以决定耦合胜负；严格证明链压缩律 $`P = \{\{a,x,c\},\{b,y,c\}\} \equiv T = \{\{a,b,z\}\}`$ 对任意外部博弈 $`G`$ 保胜负（`1,289 + 576` 组精确极小极大交叉核验通过），并证明任意白可守 $`k`$-端口模块受自由端口顶元支配（$`M \preceq U_k`$） | [G7_TWO_PORTS.md](docs/G7_TWO_PORTS.md)、`tools/g7_two_ports.py` |

## 二、我们为什么失败了（已严格证伪的路线与核心障碍）

切换到无横缝无限条带 $`\mathcal{H}_4^*`$ 后，所有试图“绕开全局动态交互”的捷径全部撞墙。真正的数学瓶颈在于**黑方任意脱先（tenuki）引发的异步时间交织**与**跨缝长程通信带宽**的叠加：

1. **静态二元配对彻底无解**：$`\mathbb{Z}^2`$ 的四方向七连密度高于二元静态配对容量上限；周期线性规划对偶与宽 12 斜条带全部 `51,825` 个规范模型的穷举严格排除了静态配对（[STATIC_PAIRING_LP_RELAXATION.md](docs/STATIC_PAIRING_LP_RELAXATION.md)）。
2. **面积 $`N \le 48`$ 的静态零通信切块全军覆没**：哪怕允许块内任意深度动态博弈、且对跨界 7 连线只守最长段并丢弃短尾巴，二维平铺的三岔交点仍不可避免地把擦角 7 连切成 $`3 + 3 + 1 = 7`$ 或 $`2 + 2 + 2 + 1 = 7`$，迫使某块硬扛 2–3 格短边。Pluhár `8×4`、`10×4`、`11×4`、`12×4`（$`N = 48`$）、宽 4 交错缝全部 343 种切法（$`N = 48`$）、453 种 $`D_4`$ 晶格下的全部 $`N \le 45`$ 平行四边形/Voronoi 瓦片，乃至彻底消除了二元边的 $`N = 48`$ 演化六边形，均已被导出精确黑胜证明树（[DEFENSE_G7_KAPPA_CZIFRA_FRONTIER_20261217.md](docs/DEFENSE_G7_KAPPA_CZIFRA_FRONTIER_20261217.md)）。
3. **宽 4 竖条带水平硬切与动态砌白墙均不可行**：沿横行硬切宽 4 竖条带会一次腰斩 4 条 `V7`，令单端帽直接黑胜；企图在实战中动态堆砌 $`4 \times 5`$ 白墙封口，则因黑方落 1–2 子造出先手即立刻脱先、绝不配合填满局部，导致手数亏空并向外泄漏 4–5 颗黑子。
4. **趁黑脱先回头清理旧战场等价于命题升级**：黑方在空白远方落第 1 子时，白方若不就地应手而回头补旧战场，等价于允许黑方在远方白拿“连落两子（让先 1 子）”开局，难度严格高于原命题。
5. **全局任意态 `2-QBF` 归纳不变量陷入补丁死循环**：对任意满足局部谓词的残局 $`\forall s \in \Phi`$ 做全称量化，会把大量从空盘根本不可达的高密度“黑子水晶”纳入防守义务；每打一块黑名单补丁就会把前序合法开局卡成假死（独立零信任审计与 4 步可达开局反例见 [AUDIT_PR46.md](docs/AUDIT_PR46.md) 与 [AUDIT_PR45](docs/AUDIT_PR45_HELLY_FREE_MOVE_LIMITATIONS_20261218.md)）。此外，双端口单列在 $`H = 15`$ 菱形测试环境下由 14 类分裂出第 15 类，警示精确等价商集（$`\equiv`$）未必保持有限小规模。

## 三、尚未封死的三条残余线索

如果未来重新启动对 `WhiteNonLoss(7)` 的冲击，最值得优先检验的三条正交入口（详述见 [docs/G7_MILESTONE_202612.md](docs/G7_MILESTONE_202612.md)）：

1. **大尺寸横向错缝静态砖块（$`N \ge 56`$）与双色正交职责分流**：`certificates/defense-g7-kappa-czifra-v1/survivors/` 中的横向错缝砖墙 `14×4 s=4`（$`N = 56`$）与 `16×4 s=4`（$`N = 64`$）沿长边保留完整 `H7`，左右每个窄端帽仅含 1 条二格边与 2 条三格边，扛过了 3,000 万节点 `prep=4` VCT 尚未被攻破（停于算力上限）。只需先跑一个 $`N \approx 32..36`$ 的“单端帽半砖生死判别”，或在大瓦片上按棋盘格黑白二染色将正/反斜向的 $`3 + 3 + 1`$ 短边正交分流给相邻异色块，即可裁决大尺寸零通信切格是否还有一线生机。
2. **无边界环面 $`\mathbb{Z}_4 \times \mathbb{Z}_{24}`$ 连续/混合势能**：在无横缝 $`\mathcal{H}_4^*`$ 上彻底抛弃离散配对账本与手工黑名单，设计局部耦合的加权 Erdős–Selfridge 指数势函数（$`4 \times 9`$ 上纯净初始势已小于 1），直接放到环面上接受对抗 `df-pn` 红队检验。
3. **异步安全博弈与单向端口偏序上界（$`\preceq`$）**：不再追求精确等价类有限，只构造一小族介于空模块与 $`U_k`$ 之间、带有限策略 DAG 证书的偏序上界原语，结合常数空行间隙的信息衰减压住跨缝通信带宽。

## 四、复现验证与配套基线

需要 Python 3.12+（`uv`）、支持 C++20 的 `g++`，以及可选的 Lean 4（`lake`）：

```bash
# 1. Python 测试与 G(7) 组合引理独立零信任验证
uv sync --extra dev --extra web --extra research
.venv/bin/ruff check src tests scripts tools/audit_g7_column.py tools/g7_gap.py tools/g7_two_ports.py
.venv/bin/pytest -q

.venv/bin/python -B tools/audit_g7_column.py          # 单列区间引理（65,408 片段穷举）与长度 15 反例
.venv/bin/python -B tools/g7_gap.py                   # g=6 解耦阈值与 64 态极小自动机检验
.venv/bin/python -B tools/g7_two_ports.py --holdout   # 双端口链压缩引理与随机外部环境压力测试

# 2. C++20 Maker-Breaker 证书求解器与反例证明树防篡改重放
g++ -O3 -std=c++20 -pthread tools/g7_frontier/fast_czifra_solver.cpp -o /tmp/fast_czifra_solver
.venv/bin/python tools/g7_frontier/test_negative_verifier.py
.venv/bin/python tools/g7_frontier/verify_black_tree.py certificates/defense-g7-kappa-czifra-v1/falsifications/black_proof_10x4_s5.json

# 3. Lean 4 规则基线与定理公理审计（零 sorry、零自定义公理）
lake build
lake env lean ConnectPlay/Audit.lean
```

### 配套形式化基线与可视化工具说明

为保证规则语义无歧义并辅助局势排查，仓库还包含两项配套基建（不替代 $`G(7)`$ 主线证明）：
- **Lean 4 形式化基线（`ConnectPlay/`，详见 [docs/LEAN.md](docs/LEAN.md)）**：形式化了无限棋盘通用规则、策略盗取定理 `not_secondWin : ∀ k, ¬ SecondWin (k + 1)`，以及 $`G(2)`$、$`G(3)`$、$`G(4)`$（`43,121` 闭包态证书提升）的先手必胜证明。
- **本地规则内核与交互棋盘（`src/connectplay/`、`frontend/`，详见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)）**：含 Zetters $`G(8)`$ 静态配对参考实现、MCTS 搜索基线与浏览器棋盘（`cd frontend && npm ci && npm run build && cd .. && .venv/bin/uvicorn connectplay.web:app --host 127.0.0.1 --port 8000`）。

## 开源许可

本项目基于 [MIT License](LICENSE) 开源。
