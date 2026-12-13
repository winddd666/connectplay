# ConnectPlay G7 Defense — Agent Handoff Bundle (Full Trajectory & Certificates)

本分支（`agent-handoff`）基于 `main@a9bc26f` 并补充了 `laptop-arch` 上的全部 G7 / `W12_TRUE` 原始实验轨迹、求解器源码、独立证书、全量 `docs/` 报告与脱敏历史记录，供其他智能体直接拉取做深度分析。

## 首选阅读入口

- **统一研究轨迹**：[`docs/G7_TRAJECTORY_20261213.md`](docs/G7_TRAJECTORY_20261213.md)
- **历史基线与对话归档**：[`docs/COMMIT_BASELINE_20260914.md`](docs/COMMIT_BASELINE_20260914.md)、[`搜索方向.md`](搜索方向.md)、[`history-talk.md`](history-talk.md)

## 新增 `W12_TRUE` 与斜条带真实轨迹/实验产物（`trajectories/`）

- **`trajectories/w12_cyc3/`**（`W12_TRUE cyclic L=3` 核心证据与全轨迹）：
  - `cyc3_mt64.log` + `cyc3_mt64.cpp`：9.47 亿节点 6 轨道全 `WHITE` 精确搜索日志（含全部 `b2 -> w2` 应手轨迹）
  - `cyc3_white_cert.log` + `cyc3_white_cert.cpp`：31.8 亿零约简节点求解器与回放日志
  - `w12_true_cyc3_white_ov_summary.json`：完整 48,370,235 条白方覆盖表的精确深度分布（depth 9–52）与 36 格落子频次统计
  - `w12_true_cyc3_white_ov_depth_le13.txt.gz`（24 MB）：4837 万条覆盖表中 **100% 全部 `depth <= 13` 状态**（共 2,146,753 条，覆盖 9–13 子全量开中盘白方应手）
  - `w12_true_cyc3_white_ov_sample_1m.txt.gz`（13 MB）：全深度均匀步长（stride=48）抽样 1,007,714 条状态
  - `dag_4UNI_cycL3_unp_k3.txt`、`dag_4UNI_cycL4_h0_k3.txt`、`dag_4UNI_cycL4_h0_k4.txt`：`W12_4UNIFORM` 黑胜攻击 DAG
  - `cyc3_exact_results.json`、`cyc4_and_open_probe.json`、`open_window_results.json`、`cert_4uni_openL2_pairing.json`、`4uni_openL3_ov.txt` 及全部 C++/Python 求解审计源码
- **`trajectories/w12branch/`**：`W12_TRUE` 双中心竖向配对两轮切换完整分支证明与查询轨迹（`b4_7`、`b4_18`、`b5_19`、`proof*.out`、`query*.out`、`proof.cpp`、`query.cpp`）
- **`trajectories/w12_transfer/`**：一维切口 `W(H, S)` 通用边界障碍全部 20+ 份 CEGAR `UNSAT` JSON（`s1d_P1/P2_L2..L10`、`b2_*`、`res_*`）与审计脚本
- **`trajectories/w12_pareto/`**：`W=12` 前沿排除完整报告与证据（`pareto_report.md`、`pareto_classification.json`、`ge4_core_results.json`、`witness_dags.json`、求解器源码）
- **`trajectories/w12_verify/`**：独立黑白方校验与交付审计脚本（`verify_black.py`、`verify_white.py`、`audit_*_deliverable.py`）
- **`trajectories/w12_replay_raw/`** & **`trajectories/slanted_w8_solvers/`**：`W=12` 回放原始 DAG（`dag`、`old.dag`、`extlog`）与 `W=8` 全部 C++ 求解器变体

## 归档报告与轻量证书

- **`docs/`**：仓库全量 145+ 份历史与 G7 防守报告（含全部 `G7_*.md`、`DEFENSE_*.md` 及交互式 HTML 可视化）
- **`certificates/`**：`g7-slanted-strip-v1/`、`g7-w12-replay/`、`g7-w12-strip-v1/` 与 `defense-rule-extraction-v1/`（15 份 `dg*-rule.json.gz` + `STRATEGY.md` + `REPORT.html`）
- **`ConnectPlay/`、`src/connectplay/`、`tools/`**：Lean 4 策略盗用定理、核心策略模块与独立审计脚本

> 完整仓库历史与测试套件位于 `main` 分支（基准提交 `a9bc26fe5be6378553df3239898019eca0838bcf`）。因 GitHub 单文件 100 MB 硬限制，未直接上传 1.4 GB 的原始未压缩 `w12_true_cyc3_white_ov.txt`，改以全量 `depth <= 13`（214.7 万条）+ 全深度 100.8 万条均匀抽样 + 全表精确统计替代。
