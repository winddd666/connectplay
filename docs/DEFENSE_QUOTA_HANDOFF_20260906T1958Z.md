# 七子防守：额度耗尽后的接续说明

开始记录于 2026-09-06 19:58 UTC，封存前补充至 20:07 UTC。本文是 V9-r2 及其首个补充包之后的增量说明，旧证据和旧恢复清单保持原字节。

## 当前判断

模型周额度最近一次实测剩 6%（20:00:04 UTC）。4% 时停止扩展并整理，2% 时停止新的模型驱动探索。额度读数是此账号的瞬时值，其他会话也可能消耗它。

amax77 上已经脱离会话运行的控制器、守护进程和搜索，不需要继续调用模型。已部署的本地 systemd 回收服务也不使用模型额度。因此额度耗尽本身不会把这些任务停掉。授权计算截止仍是 **2026-09-06 22:08 UTC，即北京时间 9 月 7 日 06:08**；只读回收持续到 22:15 UTC。

但 **ECP11 原生搜索的搜索表仅在内存中，没有可恢复的搜索断点**。日志和 `/proc` 快照只能证明运行进度，不能恢复已搜索状态。崩溃、资源限制或最终截止可能使未完成的搜索只留下 UNKNOWN 或运行记录。不能承诺每条大搜索都一定产生数学成果。

## 已完成与正在运行

| 项目 | 最新核实的状态 | 结论边界 |
| --- | --- | --- |
| paired1447 / full404 | paired 61/61 accepted structural UNSAT；full404 最终验收完成 | 有限结构筛查结果，G7 仍未解决 |
| full785 修复复查 | 20:05 已逐一验证连续 119/123 组 proof/audit/lifecycle；113 SAT、6 UNSAT | SAT 是有限库筛查存活，不是后手策略证书；剩余任务仍待完成 |
| novel 全部冷审 | 20:05 已将原 checkpoint 验证的 234 例与新增的 173 号补审合并，235/235 完成；186 structural SAT、49 structural UNSAT | 最后一例采用单独验收的精确 incidence 检查器；这是混合验收结果，不冒充单一旧检查器的整批输出 |
| ECP11 四路完整搜索 | 19:52 四路均运行，约 83.5–84.3 GiB RSS/路；服务器可用内存约 653 GiB | 尚无最终原生输出；不能将内存增长视为攻击或防守证明 |
| ECP11 准备手限制 | 独立证书复核排除每条分支至多一次准备手的进攻策略 | 若存在完整进攻策略，至少某条分支需两次以上准备手；不等于完整防守成立 |

新 C++ 搜索器 `tools/local_game_quiet_budget128.cpp` 已通过 55 个小盘暴力差分，五类非法输入拒绝和状态/时间上限检查。Q0、Q1 证书经独立集合检查器复核，与此前 Python 结果完全一致。Q2 的 500 万状态短探测返回 UNKNOWN，没有新的攻防定论。证据入口：`certificates/defense-strip-edge-coupled-v1/quiet-budget128-v1/result-v2.json`。本轮没有部署新的远端大搜索。

novel 的补审保持几何、父证明链、类型库、SAT 模型和所有子句验证，只用精确 atom multiplicity 的目标置换见证及缓存代替逐子句的重复全排列。16,384 个小结构有序对差分、相同两两交集但不同高阶交集的负例、五类篡改和真实小例均通过。173 号有 55,266 条子句，在本机 CPU6、nice19、1 GiB 地址空间上限下用 33.33 秒完成；实际缓存命中 48,089 次。完整 cold audit 入口为 `certificates/defense-novel-structural-forcing-v1/cached-terminal-audit-v1/run-local-r2/audit.json`，SHA-256 `401ddf9881507cbd68d905f40a080962c60f68139a90331a4c8790b38b08f53b`。同目录 lifecycle 已标记 complete；独立复核确认 235 个名字与全部结果逐项绑定。首次 run-local-r1 仅因导入路径配置失败，未产生数学结果；保留其 partial 记录，r2 仅修正启动环境，源代码未变。

该补审服务已经正常退出。远端旧 novel 控制器未受干预，仍可能另行完成原检查器的最后一例；若得到该结果，可作为额外交叉验证，不能重复累计个案。G7 全局问题仍未解决。

## 自动回收入口

以下服务均独立于 Codex 会话；依赖本机、SSH 和服务器继续可用。输出和封存清单都持久化到本机项目目录。

| 本地 systemd 服务 | 产物目录（相对项目根） |
| --- | --- |
| `connectplay-ecp11-xzq-results-v1.service` | `certificates/defense-strip-edge-coupled-v1/amax77-readonly-watcher-v3/live-xzq-v1/` |
| `connectplay-ecp11-xzq-progress-v1.service` | `certificates/defense-strip-edge-coupled-v1/amax77-proc-progress-v1/live-xzq-v1/` |
| `connectplay-four-v4-controller-metadata-v1.service` | `certificates/defense-goal-runtime-v1/four-v4-readonly-recovery-v1/live-v1/` |
| `connectplay-full785-finalizer-v2.service` | `certificates/defense-four-batch-forcing-incremental-v1/full-union-repair-v1/finalizer-run-v2/manifest.json` |

ECP 新回收器在 19:55 已验证首份快照及文件哈希。新增传输包装器强制每次 SSH 命令先进入 `/home/amax/xzq`，保持旧回收器的白名单、大小限制和验收逻辑。旧 v2/v3 结果观察器和 v1 进度观察器在新服务验证后停止，其产物已追加封存清单；没有向任何远端计算进程发送信号。迁移证据：`certificates/defense-goal-runtime-v1/ecp-xzq-transport-v1/migration-v1.json`。

结果回收器每 60 秒保存一次变化内容，进度观察器每 120 秒采样，控制器元数据每 180 秒采样。ECP 结构文件单文件上限 256 MiB、单次总传输上限 384 MiB；超过上限会记录跳过，远端原件仍保留。因此恢复时必须检查 skipped/read_errors/pending，不能仅凭服务退出就断言全部结果已回收。

## 恢复后的顺序

1. 读本文、V9-r2 companion 和最新增量归档清单。先验现有文件，不重开已有搜索。
2. 检查上述服务和各目录的最终 manifest。full785 只有互相绑定的 proof/audit/lifecycle 才算完成，原子写入前的 partial 文件不能计数。
3. ECP 检查 `summary.json`、`guardian-final.json`、各 lane 的 lifecycle/native/stderr 和只读回收清单。确认完整证书及独立复核前，原生 SAT/UNSAT 仅算待验；UNKNOWN 不升级为数学结论。
4. novel 从完整 rolling checkpoint 和新增 case-records 合并已完成索引；不要仅数最新窗口文件，也不要把已通过外部 UNSAT 冷审的个案漏掉。
5. 额度重置后优先完成已产出证书的冷审和接收，再决定 Q2 或更大搜索；原授权截止之后，不自动重启远端计算。

现有 V9-r2 的校验命令（19:51 已再次验证全部 1,672 个引用）：

```sh
cd /home/xzq/projects/connectplay
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/build_defense_continuity_v9_r2.py --verify
```

远端 ECP 原件目录为 `/home/amax/xzq/connectplay-ecp11-pairing128-run-r2`。novel 控制器状态在 `/home/amax/xzq/connectplay-novel-full-audit-controller-v1-20260906-state-r1`。只使用 amax77、仅在 xzq 下工作、保留至少 128 GiB 可用内存与 100 GiB 空闲磁盘，不执行删除命令。
