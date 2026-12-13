# G7 防守研究统一轨迹（2026-12-12 ～ 2026-12-13，双端并行汇总）

日期：2026-12-13。本文件承接 [提交基线 2026-09-14](COMMIT_BASELINE_20260914.md) 与 [搜索方向（2026-09-14）](../搜索方向.md)，完整记录 2026 年 12 月在 `rules-v1` 无限棋盘七子棋后手不败（`WhiteNonLoss(7)`）主线上，并行协作的两条会话轨迹（`codexp` 与 `agyp` + `/swarm`）所确立的定理、已封口支线、对应代码/证书入口以及当前最前沿问题。

> **核心约束（贯穿全程）**：保留无限棋盘的周期可组合性（拒绝随对手落子动态现铺的不可闭合策略）；纯封堵优先，白方主动制造反威胁暂不提前为主线；严格区分 **Lean 形式化**、**独立零信任可重放计算证书** 与 **仅求解器返回值**。

---

## 一、阶段时间线与产物索引

### 阶段 1：策略盗用排除后手必胜 & 三项组合机制建立（`codexp`，12-12 18:09 ～ 18:57）

1. **Lean 4 策略盗用定理**（[StrategyStealing.lean](../ConnectPlay/StrategyStealing.lean)、[ConnectPlay.lean](../ConnectPlay.lean)、[Audit.lean](../ConnectPlay/Audit.lean)）
   - 证明 `not_secondWin : ∀ k, ¬ SecondWin (k + 1)`，严格确认对任意 $k \ge 1$ 后手都不存在必胜策略，将 `G(7)` 后手最优目标锚定为 `WhiteNonLoss(7)`（后手必和/不败）。
2. **G7 防守全面复审**（[G7_STRATEGY_REVIEW.md](G7_STRATEGY_REVIEW.md)、[G7_REVIEW_20261212.md](G7_REVIEW_20261212.md)、[review_g7_same_half.py](../tools/review_g7_same_half.py)）
   - 审查 24 格联合策略与同半块应答的人为限制，转向可组合的新防守机制。
3. **机制 ①：腾手转交 `W(H, S)`**（[G7_RESPONSE_TRANSFER.md](G7_RESPONSE_TRANSFER.md)、[response_transfer.py](../src/connectplay/response_transfer.py)、[audit_response_transfer.py](../tools/audit_response_transfer.py)）
   - 建立硬目标 $H$ / 可转交软目标 $S$ 局部博弈与三条组合定理（单目标分交两块、单跨界目标充要分类 `strong / flexible / tight`、树状二部图精确消去）。
4. **机制 ②：环形拆环（Cycle Defense）**（[G7_CYCLE_DEFENSE.md](G7_CYCLE_DEFENSE.md)、[cycle_defense.py](../src/connectplay/cycle_defense.py)、[audit_cycle_defense.py](../tools/audit_cycle_defense.py)）
   - 证明纯独有格环的局部密度硬上界为 `5/6`（折合 `3.33 < 4`），同时构造 11 格三块环反例证明“跨块成环动态拆环”严格强于逐项计费的 `W(H, S)`。
5. **机制 ③：8 格双中心共享环 `T8` 达到 `15/16` 覆盖**（[G7_SHARED_RING.md](G7_SHARED_RING.md)、[shared_ring.py](../src/connectplay/shared_ring.py)、[audit_shared_ring.py](../tools/audit_shared_ring.py)、[shared-ring.html](shared-ring.html)）
   - 利用斜向紧邻双中心 `(0,0)/(1,1)` 与 6 个整数交点外圈，将周期块七连全局覆盖率由 `11/12` 推进至 **`30/32 = 15/16`**（384 条完整局部历史逐一验证）。

### 阶段 2：二维分块天花板封口与 `T8` 密度单峰定理（`agyp`，12-12 21:43 ～ 22:27）

6. **`T8` 15/16 底盘 + 越界拦截 / 势能调度（已证伪封口）**（[G7_CHASSIS_INTERCEPT.md](G7_CHASSIS_INTERCEPT.md)、[chassis_intercept.py](../src/connectplay/chassis_intercept.py)、[audit_chassis_intercept.py](../tools/audit_chassis_intercept.py)）
   - 精确测定 `debt=1`（保住双中心但共线漏出 3/5 实线）与 `surplus=1`（黑方强迫弃一手时无法存活，属“死资产”）；构造确定性 17 手双雷横穿攻击击破 `T8 + K=6` 越界拦截，并在第 72 手击破 `PotentialChassisWhite(danger_cnt=5)`。
7. **递归中心分裂定理、`k=2` 复用上限与 $N=8, 10, 12$ 单块封口**（[G7_NESTED_RING.md](G7_NESTED_RING.md)、[nested_ring.py](../src/connectplay/nested_ring.py)）
   - 证明并证书回放递归中心分裂定理（4 个嵌套共享环实例），但同时证明单点触发共享格复用倍数存在硬上限 **`k = 2`**（$\lfloor k/2 \rfloor \ge k - 1 \iff k = 2$，否决 3 中心共享环）及二维“两点定线诅咒”；零超时 Z3+CEGIS 排除 $N=8$（369 个 4-邻接八格形 + 556 个 8-邻接紧域）、$N=10$（233 双中心 + 618 紧域）与 $N=12$ 紧域突破 `15/16`。
8. **孤立块物理密度孤峰、`T8` 无缝铺法上界与 $N=10..28$ 多形混铺封口**（[G7_MIXED_TILING.md](G7_MIXED_TILING.md)、[mixed_tiling.py](../src/connectplay/mixed_tiling.py)、[g7_shapes_explorer.html](g7_shapes_explorer.html)）
   - 测出孤立块最大物理密度曲线：`N=2/4: 3.00`、`N=6: 3.50`、**`N=8: 4.50`（`T8` 唯一孤峰）**、`N=10: 4.20`；证明任何纯 `T8` 无缝铺法（含旋转/反射/非周期错位）上界严格 `15/16`（对 `G(8)=31/32`、对 `G(9)=32/32`）。
   - 零超时 Z3 排除 `N=10,12,14,16,18,20,26,28` 共 280 个混铺晶格（`V/D-` 伸出角重叠浪费 4~8 条/块），并排除全部 178 个 8 格多联骨牌的 `W(H, S)` 软硬混合策略。

### 阶段 3：一维无限斜条带 `x − 2y` 推进（`codexp` + `agyp` `/swarm`，12-12 23:16 ～ 12-13 01:12）

9. **宽度 $W=8$ 斜条带完全证伪（`codexp`）**（[G7_SLANTED_STRIP.md](G7_SLANTED_STRIP.md)、[slanted_strip.py](../src/connectplay/slanted_strip.py)、[slanted_strip.cpp](../tools/slanted_strip.cpp)、[audit_slanted_strip.py](../tools/audit_slanted_strip.py)、[attacks.txt](../certificates/g7-slanted-strip-v1/attacks.txt)）
   - 证明 `S_m = {8m ≤ x−2y ≤ 8m+7}` 仅靠有限边界守住 `open L=4,5,6`，在 **`open L=7`（27 目标、34 格、首手 `(8,1)`）被黑方击穿**；全部 153 个对称归并 `≥ 31/32` 固定分配均有开放窗口攻击 DAG，覆盖上界 `30/32 = 15/16`。
10. **宽度 $W=12$ 攻击回放与竖向配对切换机制（`codexp`）**（[G7_W12_REPLAY.md](G7_W12_REPLAY.md)、[G7_W12_PAIR_SWITCH.md](G7_W12_PAIR_SWITCH.md)、[replay_w12.py](../tools/replay_w12.py)、[audit_w12_pairs.py](../tools/audit_w12_pairs.py)、[g7_w12_true.html](g7_w12_true.html)）
    - 独立验证 `W12_4UNIFORM cyclic L=3` 的 27,936 节点黑方攻击 DAG（[cyclic3.txt](../certificates/g7-w12-replay/cyclic3.txt)），并证明只要还原 `W12_TRUE` 的中央 `H` 或中央 `D+` 七元长边，全部 55,388 条原攻击路径即被白方 105 个条件对策化解。
    - 剖析 `W12_TRUE cyclic L=3` 中双中心四列 `{4,5,6,7}` 的竖向配对 `{4,6}/{5,7}`：20 条代表两轮开局中 7 条继续配对、8 条可换回配对、**恰有 5 条代表（共 30/120 种有序开局，即两黑子共处同一正斜中央四元组且至少一子在 `r=4` 或 `r=7`）继续竖向配对必败**（3 份独立攻击 DAG 证书已归档验证）。
11. **宽度 $W=12$ 全前沿排除、一维切口 `W(H, S)` 通用边界障碍与 `cyclic L=3` 求解状态（`agyp` `/swarm`）**（[G7_W12_FRONTIER_AND_TRANSFER.md](G7_W12_FRONTIER_AND_TRANSFER.md)、[audit_w12_strip.py](../tools/audit_w12_strip.py)、[pareto-witnesses.json.gz](../certificates/g7-w12-strip-v1/pareto-witnesses.json.gz)、[transfer-unsat.json.gz](../certificates/g7-w12-strip-v1/transfer-unsat.json.gz)）
    - **无限条带前沿排除（零信任已验证）**：176 棵开放窗口攻击 DAG 严格证伪 `20,459 / 25,932`（`78.89%`）个 `≥ 46/48` 规范模型，锁定 **77 个（`1+8+68`）纯 `≥ 4` 元幸存核心**；证明全部 51,825 个模型无周期静态配对（每行需 `≥ 18` 格），且 77 个核心族的开放静态配对在 `L=3 → L=4` 精确由全可配对跳变为全 `UNSAT`。
    - **一维倾斜切口 `W(H, S)` 通用边界障碍（零信任已验证）**：10 组一维 `UNSAT` 证书 + $L=8, 10$ 攻击核 100% 落在 3 行切口边界带内，证明对**任意块长 $L \ge 2$**，`W12_TRUE` 单周期一维切块（`48/48`, `minH=3/minS=2`）均无 `W(H, S)` 解；另证实 $N=24$（$L=2$）跨带无软转移 `≥ 91/96 > 15/16` 亦 `UNSAT`。
    - **`W12_TRUE cyclic L=3` 精确搜索状态**：`cyc3_mt64`（9.47 亿节点）与 `cyc3_white_cert`（31.8 亿零约简节点）两套独立无剪枝搜索均在全部 6/6 个首手轨道返回 **`WHITE`**（与 `W12_4UNIFORM cyclic L=3,4,5 = BLACK` 鲜明分化）；但后者的 4,837 万条覆盖表在自同构规范化零搜索回放中于 `r=0` 失败，**尚未形成独立可重放白方策略证书**。

---

## 二、当前最前沿与下一步优先级

所有简单固定配对、静态底盘、二维有限独立块（含 `N=8..28` 混铺与 `N=8` 软硬混合）、$W=8$ 斜条带、以及 $W=12$ 一维切口 `48/48` `W(H, S)` 均已严密封口。当前唯一保留在牌桌上的核心候选是：**宽度 $W=12$ 斜条带上的纯 `≥ 4` 元动态防守（`W12_TRUE` 及 76 个 `47/48, 46/48` 松弛核心）**。

下一阶段最高杠杆工作排序：
1. **白胜策略压缩与可重放证书**：修复 `W12_TRUE cyclic L=3` 零搜索白方策略导出（结合显式叶配对规则压缩覆盖表而非 4,800 万条暴力哈希），解剖其真实动态防守规则（超越 [G7_W12_PAIR_SWITCH.md](G7_W12_PAIR_SWITCH.md) 的两轮配对切换）。
2. **闭环展开与折叠依赖审计**：检查 `W12_TRUE cyclic L=3` 的白方防线是否依赖模 3 绕环折叠（对比 `cyclic L=4, 5` 与开放窗口 `L ≥ 6`）。
3. **重叠窗口动态组合原理 / 更深开放窗口黑方反例搜索**：一方面探索能否把 `W12_TRUE` 的动态规则组合到无限条带（或在 $L \ge 10$ 跳过 28 条边界短轨的 `452/480 > 15/16` 块上构建动态防线），另一方面继续排查开放窗口是否存在更深的黑方杀棋。
