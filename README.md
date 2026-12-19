# ConnectPlay

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Lean 4](https://img.shields.io/badge/Lean%204-not__secondWin%20%7C%20G(2)..G(4)-4B6EAF.svg)](ConnectPlay/Audit.lean)

**这是一个尝试证明无限棋盘七子棋（7-in-a-row）后手必和，但最终未能完成证明的研究仓库。**

在无限整数方格棋盘 $`\mathbb{Z}^2`$ 的标准无禁手规则（[`rules-v1`](docs/RULES.md)）下，黑先白后轮流落子，率先在横、竖、正斜、反斜四个方向之一连成 $`k`$ 子者获胜。由策略盗取定理（本仓库已用 Lean 4 严格形式化：[`not_secondWin`](ConnectPlay/StrategyStealing.lean)），对任意 $`k \ge 1`$ 后手都不存在必胜策略；因此七子棋（$`G(7)`$）后手的最优可能结论就是**后手必和（不败，`WhiteNonLoss(7)`）**。

在经典文献中：
- **$`k \le 5`$ 先手必胜**：$`k \le 4`$ 易证先手必胜（仓库内已完成 $`G(2)..G(4)`$ 的 Lean 4 形式化）；$`k = 5`$（无禁手五子棋）已由 Allis (1994) 严格证明在 $`15 \times 15`$ 与 $`19 \times 19`$ 上先手必胜，并直接蕴涵无限棋盘 Maker–Breaker 五子棋 $`(\infty, \infty, 5)`$ 先手必胜（后手不存在纯封堵不败策略）；
- **$`k \ge 8`$ 后手必和**：已由 Zetters (1980)（以及 $`k \ge 9`$ 的 Shannon–Pollak / Pluhár 2002）通过静态二元配对严格证明后手必和；
- **$`k \in \{6, 7\}`$ 悬而未决**：夹在 $`k \le 5`$ 先手攻杀与 $`k \ge 8`$ 静态配对之间，普遍猜想后手必和，但至今没有严格数学证明。

我们围绕 `WhiteNonLoss(7)` 搭建了一整套高性能精确求解器与独立零信任验证体系，推进到了全平面 `96.67%` 周期覆盖与宽 4 无横缝无限条带上的多项精确局部定理，但在最后的全局异步闭合上撞上了结构性壁垒，目前暂时搁置。本仓库原原本本地封存了**已证成的局部组合定理**、**搜索与零信任防伪方法论**、**每一条失败路线的精确反例**，以及**尚未封死的残余线索**，供后来者（或未来的我们自己）接力。

完整的阶段复盘与重启路线图见：**[G7 阶段性里程碑与回归路标（2026-12）](docs/G7_MILESTONE_202612.md)**。

## 一、我们推进到了哪里（已严格证成的正面结果）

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
2. **面积 $`N \le 48`$ 的单色静态零通信切块全军覆没**：哪怕允许块内任意深度动态博弈、且对跨界 7 连线只守最长段并丢弃短尾巴，二维平铺的三岔交点仍不可避免地把擦角 7 连切成 $`3 + 3 + 1 = 7`$ 或 $`2 + 2 + 2 + 1 = 7`$，迫使某块硬扛 2–3 格短边。Pluhár `8×4`、`10×4`、`11×4`、`12×4`（$`N = 48`$）、宽 4 交错缝全部 343 种切法（$`N = 48`$）、453 种 $`D_4`$ 晶格下的全部 $`N \le 45`$ 平行四边形/Voronoi 瓦片，乃至彻底消除了二元边的 $`N = 48`$ 演化六边形，均已被导出精确黑胜证明树（[DEFENSE_G7_KAPPA_CZIFRA_FRONTIER_20261217.md](docs/DEFENSE_G7_KAPPA_CZIFRA_FRONTIER_20261217.md)）。
3. **宽 4 竖条带水平硬切与动态砌白墙均不可行**：沿横行硬切宽 4 竖条带会一次腰斩 4 条 `V7`，令单端帽直接黑胜；企图在实战中动态堆砌 $`4 \times 5`$ 白墙封口，则因黑方落 1–2 子造出先手即立刻脱先、绝不配合填满局部，导致手数亏空并向外泄漏 4–5 颗黑子。
4. **趁黑脱先回头清理旧战场等价于命题升级**：黑方在空白远方落第 1 子时，白方若不就地应手而回头补旧战场，等价于允许黑方在远方白拿“连落两子（让先 1 子）”开局，难度严格高于原命题。
5. **全局任意态 `2-QBF` 归纳不变量陷入补丁死循环**：对任意满足局部谓词的残局 $`\forall s \in \Phi`$ 做全称量化，会把大量从空盘根本不可达的高密度“黑子水晶”纳入防守义务；每打一块黑名单补丁就会把前序合法开局卡成假死（独立零信任审计与 4 步可达开局反例见 [AUDIT_PR46.md](docs/AUDIT_PR46.md) 与 [AUDIT_PR45](docs/AUDIT_PR45_HELLY_FREE_MOVE_LIMITATIONS_20261218.md)）。此外，双端口单列在 $`H = 15`$ 菱形测试环境下由 14 类分裂出第 15 类，警示精确等价商集（$`\equiv`$）未必保持有限小规模。

## 三、我们的搜索与求解方法体系

为了在 $`32! \sim 48!`$ 规模的博弈树和数万种晶格几何中拿到确凿结论，仓库构建了四层互补的精确搜索与符号规约工具：

1. **融合组合约简的 C++20 128-bit 位板精确求解器族（`tools/g7_frontier/fast_czifra_solver.cpp` 等）**：
   - **图论与势能约简**：融合 `PavingOracle`（二元配对快速判和）、`κ(P)` 势能下界、遗传子集剪枝（`HSP`）、连通分量拆解，以及 **Czifra (2021) 单割点/桥边分解定理**、部分配对消去与顶点支配，单线程较朴素极小极大提速 $`2000\times \sim 4000\times`$；
   - **Batch-AND 零搜索包含与自同构轨道归并（`batch_czifra_solver.cpp`）**：利用 `Dead-after-w`、子树证明回放、自由 ES-Batch 与网格自同构群规范化记忆表（`--canon-memo`）消除对称冗余；
   - **底层吞吐与低内存设计**：采用栈上零分配 `SmallVec`、扁平开放寻址哈希表 + `u64` 线性内存池、单遍 Tarjan 割点检测、`--no-policy` 低内存开关（内存占用压缩 $`12.8\times`$）及 `--threads T` 根节点工作窃取并行，单机吞吐达 `750k–1.59M nodes/s`（29.4 秒解完单端开放 `(4, 9, *)` 全部 36 个首手轨道共 `3,847` 万状态）。
2. **高速 VCT 攻击证伪器与 `df-pn` 残差爆破（`vct_t32.cpp`、`local_game_residual.cpp`）**：
   - **128-bit Maker VCT 证伪器**：以 `prep`（非强制准备步）衔接深度 `VCF`（连续单步威胁强迫杀），在毫秒至秒级筛除数千种多联骨牌与晶格瓦片，直接导出最小黑胜证明树；
   - **深度优先证明数搜索（`df-pn`）**：按最小证明/反证叶子代价在 AND/OR 树中定向爆破白方局部策略的漏防分支。
3. **无列枚举线性规划对偶与 Z3 符号综合（`static_pairing_lp*.py`、CEGIS / `2-QBF`）**：
   - **扩展 LP 有理对偶**：无需枚举指数级静态匹配列，直接通过有理对偶可行解给出“任意声明动态策略库 + 全体静态配对”的严格周期覆盖率上界；
   - **Z3 CEGIS 与冲突核提取**：在滑动窗口与 Hall-2 配对账本上用反例引导归纳综合（CEGIS）探测局部不变量边界（配套演化与反例解剖沙盒归档于 `archive/g7-202612-experiments` 分支）。
4. **一维商自动机与多端口连接矩阵测试（`g7_gap.py`、`g7_two_ports.py`）**：
   - 借鉴 Myhill–Nerode 等价商与 Lovász 连接矩阵视角，用外部有限博弈环境集作为观测算子，对局部残局做精确交互等价划分与代数链压缩。

## 四、我们的零信任验证与防伪审计方法

在海量搜索代码与辅助脚本并行的研究里，“求解器自己打印 `WHITE_WINS` 或 `UNSAT`”极易掩盖边界截断、提前退出或不可达前提等隐蔽缺陷。为此仓库执行严格的**零信任防伪审计标准**：

1. **求解器与检查器物理隔离（Untrusted Solver $`\to`$ Certificate $`\to`$ Independent Checker）**：
   - C++ 搜索器与 Z3 脚本全部被视为**不可信生成器**，必须导出显式白方策略 DAG 或黑方攻击树证书；
   - 独立检查器（`verify_czifra_policy.py`、`verify_policy_stream.py`、`verify_black_tree.py` 等）全部用**纯 Python 零共享代码**重写：对白方节点逐一校验“黑方所有合法着法全覆盖、应手合法、叶节点采用精确有理数 `Fraction(1, 2)` 核算 Erdős–Selfridge 势严格小于 1 或配对两两不相交”，并支持流式字节偏移索引在 2 GiB 内存上限内复验数百 MB 的大型证书；对黑胜反例树则同时校验二维平铺在全部 4 个方向上的七连零泄漏覆盖。
2. **蓄意篡改负向控制套件（Tamper Negative Controls，`test_negative_verifier.py`）**：
   - 为每一类独立检查器专门构造蓄意破坏的“伪造证明”（漏掉一条黑方冷门着法、偷换共享配对格、微调越界 ES 势能、剪断跨缝超边等），强制要求检查器 **100% 拒绝报错**（如 `9/9`、`5/5`、`3/3` 篡改负控全数拦截），防止检查器自身因空循环或漏判放出假阳性。
3. **双实现异构对拍与对抗红队审计（Adversarial Red-Teaming）**：
   - 关键组合引理均采用两套语义完全独立的求解实现交叉对拍（例如 `tests/test_g7_two_ports.py` 同时用“删超集位集极小极大”与“保留冗余边显式双轮树”穷举核对全部上下文）；
   - 任何宣称无限闭合的归纳不变量或自由手约化，必须接受独立红队脚本从**空盘真实可达开局前序**、**窗口平移不变性**及**回放器提前退出计数**三个维度的对抗爆破——仓库内的 [AUDIT_PR45](docs/AUDIT_PR45_HELLY_FREE_MOVE_LIMITATIONS_20261218.md) 与 [AUDIT_PR46](docs/AUDIT_PR46.md) 正是通过这一机制精准揪出了符号不变量的 4 步可达假死反例与 C++ 回放计数盲区，确保主线不留任何伪证。
4. **Lean 4 内核级公理边界审计（[ConnectPlay/Audit.lean](ConnectPlay/Audit.lean)）**：
   - 对进入 Lean 4 层的定理（如 `not_secondWin` 与 `firstWin_four`），通过 `#print axioms` 强制审计公理依赖链，确保全库零 `sorry`、零 `admit`、零自定义 `axiom`（详见 [docs/CERTIFICATES.md](docs/CERTIFICATES.md) 与 [docs/LEAN.md](docs/LEAN.md)）。

## 五、尚未封死的三条残余线索

如果未来重新启动对 `WhiteNonLoss(7)` 的冲击，最值得优先检验的三条正交入口（详述见 [docs/G7_MILESTONE_202612.md](docs/G7_MILESTONE_202612.md)）：

1. **大尺寸横向错缝静态砖块（$`N \ge 56`$）与双色正交职责分流**：`certificates/defense-g7-kappa-czifra-v1/survivors/` 中的横向错缝砖墙 `14×4 s=4`（$`N = 56`$）与 `16×4 s=4`（$`N = 64`$）沿长边保留完整 `H7`，左右每个窄端帽仅含 1 条二格边与 2 条三格边，扛过了 3,000 万节点 `prep=4` VCT 尚未被攻破（停于算力上限）。只需先跑一个 $`N \approx 32..36`$ 的“单端帽半砖生死判别”，或在大瓦片上按棋盘格黑白二染色将正/反斜向的 $`3 + 3 + 1`$ 短边正交分流给相邻异色块，即可裁决大尺寸零通信切格是否还有一线生机。
2. **无边界环面 $`\mathbb{Z}_4 \times \mathbb{Z}_{24}`$ 连续/混合势能**：在无横缝 $`\mathcal{H}_4^*`$ 上彻底抛弃离散配对账本与手工黑名单，设计局部耦合的加权 Erdős–Selfridge 指数势函数（$`4 \times 9`$ 上纯净初始势已小于 1），直接放到环面上接受对抗 `df-pn` 红队检验。
3. **异步安全博弈与单向端口偏序上界（$`\preceq`$）**：不再追求精确等价类有限，只构造一小族介于空模块与 $`U_k`$ 之间、带有限策略 DAG 证书的偏序上界原语，结合常数空行间隙的信息衰减压住跨缝通信带宽。

## 六、一键复现命令与配套基线

需要 Python 3.12+（`uv`）、支持 C++20 的 `g++`，以及可选的 Lean 4（`lake`）：

```bash
# 1. Python 测试与 G(7) 组合引理独立零信任验证
uv sync --extra dev --extra web --extra research
.venv/bin/ruff check src tests scripts tools/audit_g7_column.py tools/g7_gap.py tools/g7_two_ports.py
.venv/bin/pytest -q

.venv/bin/python -B tools/audit_g7_column.py          # 单列区间引理（65,408 片段穷举）与长度 15 反例
.venv/bin/python -B tools/g7_gap.py                   # g=6 解耦阈值与 64 态极小自动机检验
.venv/bin/python -B tools/g7_two_ports.py --holdout   # 双端口链压缩引理与随机外部环境压力测试

# 2. C++20 Maker-Breaker 证书求解器、篡改负控套件与反例证明树重放
g++ -O3 -std=c++20 -pthread tools/g7_frontier/fast_czifra_solver.cpp -o /tmp/fast_czifra_solver
.venv/bin/python tools/g7_frontier/test_negative_verifier.py
.venv/bin/python tools/g7_frontier/verify_black_tree.py certificates/defense-g7-kappa-czifra-v1/falsifications/black_proof_10x4_s5.json

# 3. Lean 4 规则基线与定理公理审计（零 sorry、零自定义公理）
lake build
lake env lean ConnectPlay/Audit.lean
```

### 仓库目录与配套工具说明

```text
ConnectPlay/        Lean 4 形式化源码（无限棋盘规则、策略盗取定理 not_secondWin、G(2)..G(4) 先手必胜与公理审计）
tools/              C++20 / Python / Z3 精确求解器、篡改负控测试与独立零信任验证脚本（含 tools/g7_frontier/）
certificates/       按轮次归档的可重放白方策略 DAG、黑胜反例证明树与 SHA-256 审计清单
src/connectplay/    Python 核心库（稀疏无限棋盘、周期分块、扩展 LP 对偶、Zetters G(8) 配对与 MCTS 基线）
tests/              Pytest 回归测试与双实现交叉核验套件
frontend/           可选本地浏览器可视化棋盘前端（详见 docs/ARCHITECTURE.md）
docs/               规则规范、数学证明文档、阶段里程碑总纲与独立红队审计报告
```

## 开源许可

本项目基于 [MIT License](LICENSE) 开源。
