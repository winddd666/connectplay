# ConnectPlay G7 Defense — Agent Handoff Bundle

本分支（`agent-handoff`）是从 `main@a9bc26f` 提取的精简分析包，供其他智能体直接读取无限棋盘七子棋后手不败（`WhiteNonLoss(7)`，`rules-v1`）的研究轨迹、组合防守策略报告、核心实现/审计脚本与轻量级独立证书。

## 首选阅读入口

- **统一研究轨迹**：[`docs/G7_TRAJECTORY_20261213.md`](docs/G7_TRAJECTORY_20261213.md)（三阶段时间线、已确立定理、已封口支线与当前最前沿优先级）
- **历史基线**：[`docs/COMMIT_BASELINE_20260914.md`](docs/COMMIT_BASELINE_20260914.md)、[`搜索方向.md`](搜索方向.md)

## 策略与机制报告（`docs/`）

- 复审总览：`G7_STRATEGY_REVIEW.md`、`G7_REVIEW_20261212.md`
- 二维块机制与天花板封口：`G7_RESPONSE_TRANSFER.md`、`G7_CYCLE_DEFENSE.md`、`G7_SHARED_RING.md`（`shared-ring.html`）、`G7_CHASSIS_INTERCEPT.md`、`G7_NESTED_RING.md`、`G7_MIXED_TILING.md`（`g7_shapes_explorer.html`）
- 一维斜条带（当前主线前沿）：`G7_SLANTED_STRIP.md`、`G7_W12_REPLAY.md`（`g7_w12_true.html`）、`G7_W12_PAIR_SWITCH.md`、`G7_W12_FRONTIER_AND_TRANSFER.md`

## 轻量级独立证书（`certificates/`）

- `certificates/g7-slanted-strip-v1/attacks.txt`：`W=8` 斜条带 153 个 `≥ 31/32` 固定分配攻击 DAG 证书
- `certificates/g7-w12-replay/`：`W12_4UNIFORM cyclic L=3` 攻击 DAG（`cyclic3.txt`）、两轮配对切换表与 3 份必败分支攻击 DAG（`pair-*.json.gz`）
- `certificates/g7-w12-strip-v1/`：`W=12` 176 棵前沿排除攻击 DAG（`pareto-witnesses.json.gz`）与一维切口 `W(H, S)` 边界障碍 `UNSAT` 证书（`transfer-unsat.json.gz`）

## 参考代码与形式化入口

- Lean 4 策略盗用定理：`ConnectPlay/StrategyStealing.lean`（及 `Rules.lean`、`Strategy.lean`、`Audit.lean`、`ConnectPlay.lean`）
- 核心策略模块：`src/connectplay/{response_transfer,cycle_defense,shared_ring,chassis_intercept,nested_ring,mixed_tiling,slanted_strip}.py`
- 独立审计/回放：`tools/{review_g7_same_half,audit_response_transfer,audit_cycle_defense,audit_shared_ring,audit_chassis_intercept,audit_slanted_strip,replay_w12,audit_w12_pairs,audit_w12_strip}.py`、`tools/slanted_strip.cpp`

> 完整仓库历史与测试套件位于 `main` 分支（基准提交 `a9bc26fe5be6378553df3239898019eca0838bcf`）。
