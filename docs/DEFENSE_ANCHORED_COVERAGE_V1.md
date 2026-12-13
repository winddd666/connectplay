本轮实现固定联合构件、合成邻块补偿的显式约束。固定策略与指定胜线均进入搜索和独立核验；导入局部策略库或指定初值仍不等同于固定策略。

`make_coverage_constraints` 保存完整固定证书、证书摘要、几何与 k 的摘要、完整物理胜线枚举的摘要和必覆盖线索引。对固定块类型，每个真实胜线交集变量恰好等于“当前证书声明的某个受保护目标是这个交集的子集”。这些变量不会被候选缩减删除，固定块也不会进入新的 oracle。变量为假只表示没有由当前声明目标计入覆盖，不能据此推断实际策略不存在任何未声明能力。

`search_coverage(..., constraints=...)` 和 `compose_library(..., constraints=...)` 使用 `connectplay-constrained-coverage-v1` 结果格式。没有合法初值时，`certificates` 和 `coverage` 均为 `null`，不产生虚构下界。任何传入初值、发现的可行解、恢复的检查点，都必须保持完整固定证书并满足全部必覆盖线。`verify_partial` 重新检查声明摘要、几何和物理线绑定，拒绝改动固定证书、篡改必覆盖线及不满足声明的未决候选。

有限上界的 `upper_bound_basis` 为 `explicit_constraints_and_replayed_attacks`，范围明确为声明的几何、k、固定能力和必覆盖线。启发式跳过未决局部游戏只影响探索 solver；它不能支持 `infeasible` 或 `optimal`。`preflight_coverage_constraints` 完全不调用局部 oracle：UNSAT 保存为可独立重查的有限排除，SAT 只称 `constraint_relaxation_sat`。有限库的 `library_optimal` 还会重新核验冻结库、固定策略和必覆盖线，重新求解更高分是否可能。

首批输入位于 `certificates/defense-anchored-coverage-v1/prepared-v2/`。15 个联合代表各选择其按 `(case, kind)` 排序的首个来源出现，在来源几何上分别扩展为 `2x1`、`1x2`，只固定第一个副本中的该块类型。每项保存物理格子编号、同周期基线 B、固定替换 C、获益 G、损失 L，以及每条损失的全部实际交集与非固定块候选。`constraints-gain.json.gz` 要求保留 G；`constraints-compensation.json.gz` 要求覆盖 B∪G。`strict-preflight.json.gz` 保存严格问题的无 oracle 预检与独立复查。

30 项已全部完成，全部严格 B∪G 条件均为已核验 `infeasible`，本批预检没有调用局部 oracle。每项 B=352/384、C=342/384，实算得 2、失 12；22 项存在没有非固定块至少两格交集的损失线，另外 8 项（582、584、598、616 号代表的两个方向）须结合多个必覆盖线与必要安全子句才能排除。后者不能写成单条胜线无邻块可接管。矩阵 SHA256 为 `825d8122a46638915c82e1c4688cd121fed977fb3483dd0df2048b3332ba5040`，准备、完整证明重放和预检合计 1378.73 秒。

初步的真实输入对照已完成：`seed-037-2x1` 的 B 为 352/384，C 为 342/384，G 有 2 条、L 有 12 条。物理线 25、29、33、37、41、45 没有非固定块的至少两格交集，严格 B∪G 在当前声明固定能力下已被排除。冻结的 130 份静态策略加 1 份基线策略，在相同固定构件、几何周期和保留 G 的条件下，精确库最优仍为 342/384。该记录在 `seed037-control-smoke/result.json.gz`，已由 `verify_partial` 重查；超出这个条件下的 342 是有限库之外的补偿进展，超过同几何 352 才是整体覆盖改进。

最小四格正控既有精确 Python 结果，也有真实 CLI 和有限库对照；固定条件下最优为 6/32，且 G、L 各有一条。新增测试覆盖小棋盘全部局部目标族对照、固定能力的真/假等式、固定块零 oracle 调用、无可行初值、未决跳过与假排除、约束/证书/物理索引篡改、受约束日志恢复、有限库最优的独立重查。

另一个四格正控明确删弱了输入库（仅改变新建正控输入，原证据保留），在相同固定构件和必覆盖线下，有限旧库精确最优为 4/32；调用真实 residual C++ oracle 两次、14 个状态后，邻块合成达到已核验的 6/32 最优。记录为 `oracle-positive-control/` 和 `oracle-positive-synthesis/`。这验证了新策略合成能够越过被冻结库的边界，不是 G7 的覆盖改进。当前相关 32 项测试全部通过，完整 runner 的 control、严格预检复用、gain 三阶段烟测也通过，记录在 `runner-smoke-v2/`。

生成入口从仓库根目录使用模块方式调用：

```bash
python -m tools.prepare_anchored_coverage NEW_PREPARED_DIRECTORY
```

输入准备完成后，`matrix.json` 冻结每项输入和旧库的内容摘要。服务器源码和输入应复制到新的 `/home/amax/xzq/` 子目录，再由 root 登记新的 guardian。运行入口示例：

```bash
python -m tools.run_anchored_coverage \
  prepared-v2/matrix.json results \
  --native /home/amax/xzq/NEW_RUN/local-game-residual-v3 \
  --workers 8 --seconds 600 --control-seconds 60 \
  --local-seconds 30 --max-states 5000000 --mode gain
```

每项先运行相同固定条件下的有限旧库对照，再运行允许产生新邻块策略的搜索。默认转向保留 G；显式选择 `--mode both` 时，严格预检已独立证明不可行的项直接复用该记录，不再调用 oracle。`--attack-source PATH` 可添加已证攻击；所有攻击在进入证明约束前重放。输入导入和核验、搜索设置、搜索总时间、oracle 求解、新证书生成、新证书重放、最终完整验证分别计时；搜索内的子阶段包含在搜索总时间中，不再相加作为总耗时。

每个有结果的 control/gain 阶段另存 `coverage-transition.json`，按已核验结果的 SHA256 绑定实际覆盖集合、保留增益、补回和仍缺失的原损失，并给出接管每条胜线的实际块、交集和证书目标。解释工具 `python -m tools.explain_anchored_preflight MATRIX NEW_OUTPUT` 可缩小严格不可行问题的必覆盖线核心；它只解释已绑定的预检，完整局部证明仍以原 `strict-preflight.json.gz` 为准。

30 项的小核心解释已保存为 `strict-core-explanations.json`。22 项可由一条必覆盖线排除；剩余八项得到 3、5 或 10 条必覆盖线的核心。核心是经删除逐条检查后仍不可行的有限子集，不声称最小基数。582/598 号两方向分别得到 5/10 条，584/616 号两方向分别得到 3/5 条；每条核心线的真实坐标、全部块交集和非固定候选随记录保存。

`prepared/` 保存首轮生成在第 4 份历史证明元数据格式差异处停止的现场，不能当作完整矩阵。修复支持两种经原索引摘要绑定的旧证明格式后另建 `prepared-v2/`，原文件和原生成源码 `prepare-source-attempt1.py` 均保留。`source-preparation-v2/` 保存实际生成和预检所用源码；随后只增加了求解与证明的分段计时。任何最终部署应再冻结当前完整运行源码和原生二进制。

当前运行源码快照在 `source-runtime-v3/sha256.json`，比准备快照另有分段计时与结果接管集合导出；未改变固定能力、必覆盖线或预检判定。它列出当前约束模块、CLI、生成器、runner、解释工具与新增测试的摘要。v2 与 v3 之间只有解释工具的长行格式调整，实际 30 项核心解释对应 v2 记录的源码。

所有排除只涉及固定的声明能力、几何、周期和指定物理胜线，不能扩展为七子防守的整体不可能性。服务器执行仍须在 xzq 内、不影响已有任务、不删除文件，并由登记的守护在北京时间 2026-09-06 08:59 开始停止，09:00 前全部结束。

30 项 gain 队列已于 2026-09-05 17:06:30 UTC 在 amax77 的 `/home/amax/xzq/connectplay-anchored-coverage-v1-20260906` 启动。监督器 PID 3994059、受保护 runner 的 session/pgrp/PID 3994061；对应启动时钟为 132562633、132562664，UID 1000。候选 CPU 限在 16–31，监督器实际采样选出 `[16,17,19,20,21,22,23,24]`，8 核采样忙碌率均为 0；nice=19，已在 `/proc` 确认每进程继承 16 GiB 虚拟地址空间上限。

运行参数为 8 workers、每项 180 秒纯搜索（排除输入初始化）、最多 3000 轮、5,000,000 局部状态、单次局部 45 秒、原生进程 90 秒、有限旧库对照 60 秒。控制、生成证明和独立重放均属于登记的受限 session。监督器总预算 7500 秒，实际 TERM 点是 2026-09-05 19:11:20 UTC，硬结束点 19:11:30 UTC，早于用户绝对截止；守护保留 64 GiB 可用 RAM、8 GiB 空闲硬盘。CPU 不与 root 指定的 32–47 候选池重叠。

部署载荷摘要为 `9b17f2ded0b4d782b1b7d23b9fdaa18e8816c13bae5432d5cca715de45903849`（262,165,932 字节），服务器逐一核对了 316 个载荷文件。完整依赖含 z3 4.16.0、静态 residual v3 二进制、已验 guardian 与 root 的 `run_guarded_research.py`；后两者摘要分别为 `8496f442e5406c2366c29fc6e2fd93a63e7724c095754f2f767ac1828002a6af`、`ba08707f6441063ea7408fe8ad4d135e19319bed7e32ff0f837d872037ce01ec`。本机部署证据和配置保存在 `certificates/defense-anchored-coverage-v1/deployment-amax77/`。

首项 `seed-037-2x1` 已完成：旧库精确最优 342/384，gain 搜索结束仍为已核验 342/384，状态 `time_limit`。搜索 109 轮、2548 次局部调用、29,150,366 个局部状态；初始化 17.001 秒，纯搜索 180.045 秒。gain 结果 SHA256 为 `18ac2c749cd6ab3902a354d04fb4092ba0fdd3aa32361e2d5d36d68d7ae51cfc`。这只说明此次预算内没有改进，不能把 342 当作任意邻块策略的最优值。独立于远端运行批的物理块审计见 `docs/DEFENSE_PHYSICAL_ANCHOR_AUDIT_V1.md`。

30 项 gain 批已于 2026-09-05 17:32:23 UTC 正常结束，守护以 `jobs_finished` 退出，监督器记录 exit_code=0、remaining_members=0。全部 30 个有限库对照为 342/384 的 `library_optimal`；30 个 gain 结果均仍为 342/384，状态为 28 个 `time_limit` 和 2 个 `smt_unknown`。本批累计 2143 轮、49,305 次局部调用、976,689,410 个局部状态。583 的 1×2 问题保留 1 条未决记录/启发式跳过。预算内没有找到更优补偿，不构成任意邻块策略的最优性证明。

60 份完整终态结果、摘要、逐线接管记录与守护证据已复制到本机 `deployment-amax77/terminal-evidence/`，193 个证据文件逐一核对 SHA256、长度，以及 summary/result/transition 的摘要绑定。归档包 `terminal-evidence.tar` 为 958,801,920 字节，SHA256 `58517f071e8231e0e38f8a79bae5aaab078d41b16de06a707f702d0bb622c9a7`；核验记录为 `terminal-archive-audit.json`。复制后本机仍有 200,784,580,608 字节空闲，原服务器证据和逐轮日志均保留。本地归档核验检查字节和结果绑定，完整策略重放已由冻结的远端 CLI 执行。
