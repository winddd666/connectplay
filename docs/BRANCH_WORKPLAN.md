# 分支分工与下一次暂停/汇合计划

状态：当前执行依据  
快照日期：2026-08-02  
协调分支：`main@55c5911`  
运行时共同基线：`integration-v3-base@a4514ab`  
形式化共同基线：`formal-roadmap-v1@26e92fe`

本文回答三个问题：每条现有分支现在负责什么、工作进程应在何处暂停、协调者下一次如何汇合结果。
它不预先决定下一轮需要多少 worktree。只有到达本文的接口和验收门槛后，才创建临时集成 worktree
或决定是否拆出长期分支。

## 1. 不变约束

- `main` 是协调与验收入口；工作分支不得自行互相 merge、rebase 或改写历史。
- 每次汇合只接受明确 SHA，不接受“合入某个仍在移动的分支”。
- 本机没有 GPU，禁止在本机创建 CUDA context。GPU 开发和验收使用 `amax77`/`amax78`；
  `nju-beast` 的 RTX 5060 Ti 仅作保底，不替代 A800 性能验收。
- CUDA 运行时保持 k 无关；Neural 训练覆盖 k=3,4,5,6。可以按 k 评测或选择 champion，但本轮不复制
  四套训练和运行时代码。
- Neural/CUDA 输出只能指导证明搜索的顺序，不能删除必须检查的防守分支。所有证书必须由独立
  replay/checker 验证。
- G5 尚未完成，目标仍是无限棋盘上的 `FirstWin 5`。G6 是开放问题，本轮不启动空盘完整证明搜索。
- 已存在但未提交的 `main:certificates/g4-v1.txt` 与
  `g5-lean-search:docs/G5_G6_RECOMMENDATIONS.md` 属于保留材料，不得覆盖、删除或顺手提交。

## 2. 逻辑分层与当前缺口

长期结构按职责而不是按 k 划分：

```text
Multi-k Neural / CUDA guidance
              |
              v
Search Runtime: PNS / DFPN / threat search
              |
              v
canonical certificate + independent replay
              |
              v
Formal Verification: Lean checker + finite-to-infinite bridge
```

当前物理分支还没有完全对应这四层：

- 通用 PNS/DFPN/threat search 代码暂时位于 formal/G5 谱系；
- CUDA/Neural 运行时位于 `integration-v3-base` 谱系；
- 两边都从 `6b99451` 演化，但尚未共享对方实现；
- 因此当前没有可直接投入工作的独立 Search Runtime 分支，也不能把 formal 分支整体并入 CUDA 分支。

在下一次暂停前，`g5-lean-search` 可以暂时承载 proof-guidance 的 P0/P1 消费端工作，因为现有 PNS
实现在那里。相关提交必须 k 无关并与 G5 定理提交分离。是否抽出长期 Search Runtime 分支，在
P0/P1 冻结后再决定。

## 3. 全部分支登记

### 当前承担工作的分支

| 分支 | 当前 SHA | worktree | 本轮职责 | 下一暂停点 |
| --- | --- | --- | --- | --- |
| `main` | `55c5911` | `/home/xzq/projects/connectplay` | 协调文档、接口裁决、验收和合并 | 收齐各工作分支的固定 SHA 与报告 |
| `g5-lean-search` | `26e92fe` | `artifacts/worktrees/g5` | G5 参数化模板；暂时承载 P0/P1 Search 消费端 | G5-1 可独立构建；P0/P1 若开始则单独提交和验收 |
| `cuda-search-runtime-v3` | `a4514ab` | `/tmp/connectplay-cuda-integration-worktree` | Neural/MCTS 运行时优化；之后才接 proof-frontier producer | 完整多 k 对局报告及生命周期回归通过 |
| `multi-k-neural-v1` | `a4514ab` | `/tmp/connectplay-cuda-neural-integration-v2` | 多 k 训练、价值评测、arena 与棋谱积累 | 控制种子和 repeated-rollout 报告可复现 |

### 已准备、按依赖启用的分支

| 分支 | 当前 SHA | worktree | 职责 | 启用条件 |
| --- | --- | --- | --- | --- |
| `formal-core` | `26e92fe` | `artifacts/worktrees/formal-core` | `Reachable`、halo/outside、有限/无限对应、共享 checker | 有独立共享语义工作包，不与 G5 专属定理混写 |
| `g6-research` | `26e92fe` | `artifacts/worktrees/g6` | G6 棋谱、模板、可重放有界证据 | Neural/搜索证据形成明确问题；不得提前做空盘全搜索 |

worktree 存在不表示必须为它常驻一个 Codex 进程。没有满足启用条件时，这两条分支保持静止。

### 冻结基线与历史分支

| 分支 | 当前 SHA | 处置 |
| --- | --- | --- |
| `cuda-neural-integration-v3` | `a4514ab` | 当前不可变集成基线；不得继续提交 |
| `cuda-neural-integration-v2` | `3bf1856` | 已被 v3 包含，只读保留 |
| `cuda-neural-integration` | `acc180d` | 已被 v3 包含，只读保留 |
| `cuda-neural-adapter` | `f491a54` | 已被 v3 包含，以 `cuda-a800-runtime-v2` tag 保留 |
| `multi-k-neural-v0` | `dfc6eb4` | 已被 v3 包含，只读保留 |
| `policy-value-v0` | `d338402` | 已被 v3 包含，只读保留 |
| `cuda-batched-search` | `31a78ee` | 旧原型；tip 的两份 patch 已有等价提交进入新谱系，不再合并 |

本轮不删除、不重命名这些历史分支。它们用于追溯，不接收新任务，也不能作为下一次汇合的 source。

## 4. 当前工作分工

### 4.1 协调者：`main`

负责：

- 维护本文、共享 schema 与验收结论；
- 记录每个工作进程的 expected head、实际 head、测试和远程环境；
- 裁决共享文件变更，创建临时集成 worktree；
- 只合并通过门槛的明确提交；
- 保证失败实验仍有原始报告，但不会被表述为通过。

本轮 `main` 不直接开发 CUDA kernel、训练代码、PNS 或 G5 定理。共享依赖文件如 `pyproject.toml`、
`uv.lock`、跨层协议版本由协调者串行处理，工作进程需要修改时先在报告中提出。

### 4.2 G5 与临时 Search 消费端：`g5-lean-search`

第一优先级是 G5-1：把固定十字战术改成真实状态上可调用的参数化定理，显式表达白方安全和关键点
空闲条件，并保留现有固定十字作为回归。指定有限中盘或不可达 `crossState` 不能冒充 `FirstWin 5`。

第二个独立工作包是 proof-guidance P0/P1：

- P0 输入明确携带 k、有限几何、双方棋子、行棋方、ply、可缺失 last move 和搜索给出的精确候选；
- 输出只为这些候选给出稳定排序，并携带 evaluator/model/checkpoint 身份；
- P1 先实现 CPU fake guidance，验证有无 guidance 时结论语义相同、证书均可独立 replay；
- 报告 proof nodes、unknown rate、persistent AND branching、side-branch closure cost 与 top-k recall。

G5 定理、通用 Search 契约、benchmark 数据必须分成可单独挑选的提交。P0/P1 未完成不阻塞本轮
CUDA+Neural 汇合，但会阻止 Search+CUDA 的 P2 集成。

### 4.3 共享形式化：`formal-core`

只接收可同时服务 G5/G6 的语义基础：

- 有限/无限胜线对应；
- `Reachable` 与终局约束；
- halo/outside 状态、外部暴露预算；
- 从 checked certificate 到 `WinningStrategy` 的桥；
- checker soundness 与 `Audit.lean` 公理审计。

G5/G6 专属模板、胜率、预算曲线和未经桥接的局面结论不进入该分支。若与 G5 同一进程开发，先提交
共享基础，再提交 G5 专属内容，使 `formal-core` 可以 fast-forward 到共享提交而不吸收 G5 结论。

### 4.4 CUDA：`cuda-search-runtime-v3`

CUDA 有两个消费者，但本轮按依赖顺序执行：

1. 当前任务：服务 Neural/MCTS/self-play/arena。完成 k=3,4,5,6 的完整对局测量，再优化跨局调度、
   batch fill、CPU/GPU overlap、取消、回退和资源回收。
2. 后续任务：服务 PNS/DFPN proof frontier。P0/P1 通过前只能做无侵入的 batching feasibility 测量，
   不得自行设计另一套 proof state，不得伪造 legal history。

CUDA 分支不修改模型损失、训练样本含义或 champion 门槛，不针对 G6 写专用路径。当前可信性能结论
仍限定为已有 A800 workload；短局自博弈更快不能代替完整证明搜索加速结果。

### 4.5 Neural：`multi-k-neural-v1`

本轮完成：

- value-weight 4 的 seed 1/2 控制实验；
- repeated-rollout value evaluation，区分单局标签噪声与价值预测误差；
- k=3,4,5,6 分项的原始指标、400 局配对 arena 与 Wilson 区间；
- 带 manifest、Git SHA、checkpoint hash 和生成参数的多 k 棋谱积累。

训练代码保持共享多 k。各 k 可以使用不同抽样权重、评测门槛或部署 champion，但任何拆模型决定都要有
对照实验。Neural 分支不修改 CUDA IPC/队列生命周期，也不从本分支启动 G6 空盘证明搜索。

### 4.6 G6：`g6-research`

当前保持 parked。允许的下一工作是收集棋谱、分析高阶 threat/template、保存有界搜索曲线和规范证书。
每项结果必须标记为 `model_estimate`、`search_evidence`、`finite_position` 或 `infinite_theorem`。
Neural 水平、CUDA 吞吐或有限窗口 proven 均不能单独触发完整 G6 搜索。

## 5. 下一次统一暂停

暂停是一个可审计 checkpoint，不要求三个方向同时“完成最终目标”。协调者发出暂停指令后，各工作
进程完成当前原子操作，不再领取新任务，并交付：

1. 分支、worktree、起始 SHA、暂停 SHA；
2. 按职责分组的 changed files；
3. 已运行命令、退出状态和关键原始数字；
4. GPU 报告中的 host、物理 GPU index、GPU UUID、设备名、Torch/CUDA 与峰值显存；
5. CPU 对比的 host、CPU 型号、进程/线程数和相同 workload 参数；
6. 数据 manifest、checkpoint、benchmark 和 certificate 的路径及 hash；
7. 未通过门槛、已知回归、接口变更请求和下一步；
8. `git status --short`。除预登记保留材料外，待合并提交必须可从干净 worktree 复现。

### G5/Search 暂停门槛

- G5-1 参数化模板可由固定 Lean 工具链构建，无 `sorry`、无新增未声明公理；
- 固定十字回归仍通过，文档不声称已经得到 `FirstWin 5`；
- `docs/G5_G6_RECOMMENDATIONS.md` 已审阅并明确选择保留、拆分吸收或继续暂存；
- 若提交 P0/P1：无 guidance 与 fake guidance 的结论和独立证书检查一致；P0/P1 与 G5 提交分离。

### CUDA 暂停门槛

- 在 A800 上报告完整对局的 k=3,4,5,6，而不只报告 evaluator 或 12-ply 短局；
- 同机 CPU 基线、等 workload、预热和重复次数明确；
- 分开报告 queue、encode、device、decode、树搜索与端到端时间，以及 batch fill/padding；
- correctness、取消、fallback、子进程退出、RSS/VRAM 生命周期测试无回归；
- 性能未过门槛时保留 opt-in，并如实提交瓶颈报告，不通过删样本或缩短对局制造通过结果。

### Neural 暂停门槛

- value-weight 4 seed 1/2 与 seed 0 使用相同数据切分、预算和 arena 协议；
- repeated-rollout 报告按 k、ply、候选数和 seen/novel strata 分解；
- arena 保留颜色互换、配对 seed、原始胜和负计数及 Wilson 下界；
- 现有 raw metric 不因新增 gate 被隐藏或放宽；所有正式结果绑定不可变 manifest/checkpoint hash。

### 协调者暂停检查

- 逐项确认 SHA 可达、报告引用存在且 worktree 状态已知；
- CPU 侧运行对应 lint/test，形式化侧运行 `lake build` 与公理审计；
- 三个已知 sandbox Unix-socket 测试若再次失败，只能在记录环境差异后于 sandbox 外复跑；
- 不因为另一分支尚未完成而把已通过的独立 checkpoint 留成未提交状态。

## 6. 下一次汇合顺序

### A. CUDA + Neural 运行时汇合

前提：CUDA 和 Neural 各自提交固定 SHA，并分别通过上述暂停门槛。

1. 以 `integration-v3-base@a4514ab` 创建一个临时集成分支/worktree；到此刻才决定名称和路径。
2. 协调者按明确 SHA 合入 Neural 结果，再合入 CUDA 结果；工作进程不得预先互相 merge。
3. 冲突按职责解决：模型/数据/训练语义以 Neural 契约为准，IPC/调度/生命周期以 CUDA 契约为准，
   共享依赖和 adapter 由协调者裁决。
4. 本地只运行 CPU lint/test；随后在 A800 运行集成 correctness、完整多 k 对局和资源生命周期验证。
5. 全部通过后才打新的不可变 integration tag。失败则保留集成报告，回到对应工作分支修复，不移动
   `integration-v3-base`。

本次汇合不自动包含 formal/G5/G6 谱系，也不自动进入 `main`。是否把新基线合入 `main` 是下一项
显式发布决策，不能在性能作业仍运行时顺手完成。

### B. G5 + Formal 共享基础汇合

该汇合与 A 独立，不等待 GPU：

1. 先识别 `g5-lean-search` 中纯共享语义提交；
2. `formal-core` 只 fast-forward/接收这些共享提交并运行完整 `lake build`、checker 测试和公理审计；
3. G5 专属参数化定理留在 G5 分支，随后从已验收的 `formal-core` 同步共享基础；
4. `g6-research` 不接收 G5 专属结论。重新启用 G6 时，只同步已验收的 `formal-core`。

如果共享与 G5 专属修改混在同一个不可分提交中，暂停并先拆分提交；不得靠整分支 merge 绕过职责边界。

### C. Search + CUDA proof-guidance 汇合

这不是 A 的默认组成部分。只有 P0/P1 CPU 验收通过后才执行：

1. 冻结 Search 输入/输出 schema 与 consumer SHA；
2. 从最新已验收运行时基线创建一次性 Search+CUDA 集成 worktree；
3. 只引入所需的 PNS/DFPN/search/certificate 提交，不把整个 formal 历史当依赖打包；
4. CUDA 实现跨 root/shard 的 proof-frontier batching，首版只复用 policy 排序；
5. 对照 no-guidance、CPU fake-guidance、CUDA guidance 的状态语义、证书 replay、节点数和端到端时间；
6. 通过后再决定是否形成长期 Search Runtime 分支。此阶段仍不启动 G6 空盘完整搜索。

## 7. 汇合后的分支处理

- 通过验收的旧 head 先以 tag 或报告中的 SHA 固定，不立即删除分支。
- CUDA 与 Neural 下一轮是否从新 integration 基线继续，由协调者在汇合完成后下达；两边不得自行
  merge 新基线后继续跑，以免验收对象移动。
- `formal-core`、`g5-lean-search`、`g6-research` 是否继续占用三个 worktree，按下一轮实际并行任务
  决定；worktree 数量不视为架构承诺。
- 只有当 P0/P1 的依赖和修改范围稳定后，才决定是否新增独立 Search Runtime worktree。
- 历史分支的归档或删除推迟到新 integration 与 formal checkpoint 都有可重现 tag 之后。

## 8. 工作进程交接模板

```text
role:
branch/worktree:
start SHA:
pause SHA:
changed files by ownership:
tests and exit status:
benchmark/arena/certificate artifacts:
GPU host:index/UUID/model (or CPU-only):
CPU host/model/processes/threads:
passed gates:
failed gates and regressions:
interface changes requested:
git status --short:
recommended next task:
```

技术细节分别见 `NEXT_DEPLOYMENT.md`、`FINITE_TO_INFINITE_ROADMAP.md`、`G5_FORMALIZATION.md`、
`G6_RESEARCH.md`，以及运行时谱系中的 `plans/cuda-neural-search.md`。若这些文件与本文在“谁能合并、
何时暂停”上冲突，以本文为准；算法与 schema 细节仍以各专项文档为准。
