# 七子防守长跑恢复清单（2026-09-06）

这份清单用于 Codex 周额度耗尽、终端断开或会话重启后的只读接手。远端计算不依赖当前 Codex 会话。

## 授权边界

- 唯一远端主机：`amax77`。
- 唯一远端工作根目录：`/home/amax/xzq`。
- 硬截止：`2026-09-06T22:08:00Z`，即北京时间 `2026-09-07 06:08`。
- 只用空闲资源，`nice=19`，`MemAvailable >= 128 GiB`，不挤占已有任务，不执行删除操作。
- Codex 周额度到 2% 时停止发起新的模型探索，转入冷审和文档整理；已经冻结并启动的计算包继续由自身资源守卫运行，最迟在硬截止自停。

授权原件为 `certificates/defense-goal-runtime-v1/authorization-amendment-20260906-v1.json`，SHA-256 为 `f3dc9dd058891b5946bda5405fdaf73dc5a5231879a7f7ddeec3e43a236ef361`。额度连续性补充记录为 `certificates/defense-goal-runtime-v1/quota-continuity-amendment-20260906-v2.json`。

## 已脱离会话的 strip 长跑

最终时域计划为 `certificates/defense-strip-diagonal-compact-v1/final-horizon-r25-r30-plan-v1.json`，SHA-256 为 `355e4729db0960557c3d07abdc8b601bacf65a0a3f2e54792fc6432f9bac2f9e`。部署记录 SHA-256 为 `37ac9f7355d2407e32c4d1e6f3bd5c3a2080bd6c3eb5cc12b36bac05fe161527`。

六个守护进程对应 r25--r30；2026-09-06T15:28:56Z 的 PID 为 2566756--2566761，PPID 均为 1，nice 均为 19。它们先等待 r13--r18 的干净 `batch-summary.json`，再检查物理核及 SMT 同胞空闲和各自的内存红线，最后以前台子进程运行冻结包。所有事件和结果均追加写入：

```text
/home/amax/xzq/connectplay-strip-diagonal-compact-handoff-r25-v1
...
/home/amax/xzq/connectplay-strip-diagonal-compact-handoff-r30-v1
```

实际求解输出写入：

```text
/home/amax/xzq/connectplay-strip-diagonal-compact-v1-20260906-run-r25
...
/home/amax/xzq/connectplay-strip-diagonal-compact-v1-20260906-run-r30
```

只读检查命令：

```bash
python tools/check_codex_weekly_quota.py --live
ssh amax77 'date -u; awk "/MemAvailable/ {print}" /proc/meminfo; pgrep -af "pairing-dfpn-po|connectplay-strip-diagonal-compact-handoff-v1.py"'
ssh amax77 'for n in 25 26 27 28 29 30; do d=/home/amax/xzq/connectplay-strip-diagonal-compact-handoff-r$n-v1; find "$d" -maxdepth 1 -type f -printf "%f\\n" 2>/dev/null; done'
```

## 会话恢复

在工作目录恢复最近会话并保留当前权限配置：

```bash
codex resume --last -C /home/xzq/projects/connectplay --sandbox danger-full-access --ask-for-approval never
```

若主周额度已经归零，只需让远端守护进程继续；重置后运行上面的命令，读取各目录的 `events.jsonl`、`final.json` 和 `batch-summary.json`，再把结果拉回本机做独立冷审。不要因为会话中断重新启动同一个 revision。

## 本机 paired 404 类型冷审

404 个新强迫类型的完整树、源实例和命中重放冷审已在本机完成。运行使用逻辑 CPU 6、
`nice=19`、单 worker 和 8 GiB 地址空间上限。主审覆盖 405/405 个 minimization 检查点，得到
159 个七目标和 245 个八目标保留类型；独立终审又核对全部 809 个检查点文件、连续前缀和身份哈希，
重放 24/36/48 格强迫树、404 个来源攻击及 24,644 次模型嵌入判定，并通过八类篡改拒绝测试。

- 检查点：`certificates/defense-paired-safe-transport-v1/full-cold-audit-local-v3/checkpoints`
- 最终结果：`certificates/defense-paired-safe-transport-v1/full-cold-audit-local-v3/audit.json`
- 独立终审：`certificates/defense-paired-safe-transport-v1/full-cold-audit-final-acceptance-v1/acceptance.json`
- 最终收口：`certificates/defense-paired-safe-transport-v1/full404-final-acceptance-collection-v1.json`
- 自动续跑部署记录：`certificates/defense-paired-safe-transport-v1/full-cold-audit-local-v3-autoresume-deployment.json`
- 启动器 SHA-256：`db04d3c5eda712cefdaa8f49277b7ece55a11dfd44ea3adeb1d2c76efaf11e5b`

主审、终审和最终收口 SHA-256 依次为
`e388a33f0f3af65315bdebbcbfb24e5647abd32bb3448d3b4ac0b17f819391e6`、
`a18e81822cdd951b21c51192e9cd3ed7c89cf8a90917059dafd6702133197341`、
`f79d39a2e450ef6ca5dbb9cbe497f4130299eb3ca760525af636d2e17efbec17`。
检查点 manifest SHA-256 为
`746dd02ec01b6c4f44b8460fc0612f7382e8e3e31051b753149c8975234332db`。
自动交接记录仍保留在 `certificates/defense-paired-safe-transport-v1/full-cold-audit-local-v3-autoresume-transition.json`；
其中 244 个检查点是运行期快照，不是最终完成数。

为避免桌面应用 scope 退出时连带终止守卫，运行期又在 `systemd --user` 下增加两层只等待的接管服务。
`connectplay-full404-audit-watchdog-v1.service` 与
`connectplay-full404-acceptance-watchdog-v1.service` 均以 PID 与 start-token 绑定原进程，并在独立
ControlGroup 内使用 `CPUAffinity=6`、`Nice=19`、`MemoryMax=8 GiB`。主审和终审先行正常完成，
两个 unit 都只观察到完成状态后以 `success` 退出，没有启动重复工作；相关本机进程现均为零。
部署记录 SHA-256 为 `6b17061ddc93873e323d70e3a87c96499e0acc137df051ecb069e8dc101416f3`。

## amax77 four/triple 增量筛查

r9 与 r10 各有一个按小时滚动的自动控制器。根据 15:43Z 已观测到的强排序效应，r9 静态划为 rank 4--749，r10 静态划为 rank 750--891，两者交集为零；已完成的 rank 892--899 补齐整个 773 项全集。第一轮 v2 接力正确生成了检查点和新任务，但冻结包漏带 `vendor/z3`，两个 worker 因 `ModuleNotFoundError: z3` 在写出 lifecycle 前退出。失败包、launch 和 traceback 均原样保留，不能作为完成结果。

恢复包补齐并逐文件绑定 39 个 `vendor/z3` 文件；远端独立导入返回 z3 4.16.0。恢复 runner 分别从全新路径运行，r10 已写出首个完整 lifecycle，r9 已通过持续存活和零失败检查。当前 v3 控制器 PID 分别为 2580598、2580600，PPID 均为 1，nice 均为 19；它们在每个小时边界等待旧进程完全回收，冻结检查点、生成确定性 tar 与哈希，再用全新 source/run 路径续跑。求解最迟 22:03 UTC 停止，留五分钟归档，控制器最迟 22:08 UTC 退出。

事件日志：

```text
/home/amax/xzq/connectplay-four-batch-incremental-autocontroller-v3-20260906-r9/events.jsonl
/home/amax/xzq/connectplay-four-batch-incremental-autocontroller-v3-20260906-r10/events.jsonl
```

v2 冻结 builder 的本地部署记录及 SHA-256：

- `certificates/defense-four-batch-forcing-incremental-v1/deployment-autonomous-controller-builder-r9-v3/deployment.json`: `a1638feb74a392a9ebd5cfa5053a6f5b377bf69d614344cb55b651eab3bbee79`
- `certificates/defense-four-batch-forcing-incremental-v1/deployment-autonomous-controller-builder-r10-v3/deployment.json`: `78a9ba2f5e225ba2c184b81f34868e6ebb3b1ed7773b077deaa2c6f2c25e024e`
- v2 acceptance：`4ced7f58c4cf2f704c924c036e0b7f4fd65fac8276be4a6fc23288ff71a64a33`
- v1 到 v2 的追加式替换记录：r9 `4f46b251c892725528329b8115e51f4cf409825e734b7e3785f8b3b423fd08fd`，r10 `74fabe72628f2be6121db2bb9db1291914b3a4dae4330eff0dd463b61299cb15`
- g01 缺失 z3 失败与 v3 恢复的完整 acceptance：`certificates/defense-four-batch-forcing-incremental-v1/autonomous-controller-recovery-g01-v1/acceptance.json`，SHA-256 `4df94988b7cf5965cfb95ba3888fbb32c355f4a41d0d176b18cda2f7113e0857`

控制器遇到已有目标路径、哈希/boot/job/launch 不符、物理核或 SMT 同胞繁忙、可用内存低于 128 GiB、可用磁盘低于 100 GiB，或旧进程越过硬截止时，会追加 `controller_failed` 后退出，不覆盖或删除任何证据。

## amax77 novel triple 全量冷审

novel triple 的滚动控制器 PID 为 2568965，PPID 为 1，nice 为 19；允许的逻辑 CPU 仅为 39、42--45、59、60、63。它已绑定当前 r7 supervisor 的 PID 与启动 token，防止 PID 复用误接。每小时生成不可变 checkpoint evidence、record 和 run，窗口依次止于 01:00--06:00，最后一个短窗止于北京时间 06:08。

状态根目录：

```text
/home/amax/xzq/connectplay-novel-full-audit-controller-v1-20260906-state-r1
```

关键哈希：

- archive：`3776b4ed6883bfbb514ebddd6267667c54acc823a2333d03781090814cff768f`
- deployment：`d58b5c934c379cd6b98ff688d08aaa4620ef2b7de3cfcdc28b4190839d4f706e`
- acceptance：`ff7e8d989f67fe01336abd1c9b257443ef2a70ac56ceddd511d5c7cbf62f54a6`
- source manifest：`8e5d9a3bd79e81e477f9b22340c6ec26992e02bcd70ba795ebaf53244a9ece8c`
- controller：`d8368a51d30434cd3468ed3dea9857d215c32e6f2263efaafb2534f2eb24fad1`

远端合成烟测已经把基础 90 项、2 个逐例结果和 8 个外部已审 UNSAT 合成为 10 条记录，并通过 `validate-only`。控制器异常退出时必须从同一冻结 source 启动到全新的 `state-r2` 一类目录，不得覆盖 `state-r1`。

## amax77 paired 九/十目标定向挖掘

控制器 PID 2577753、PPID 1 在物理核 29、30 上以 nice 19 运行，排除 SMT 同胞 61、62。状态与结果分别位于：

```text
/home/amax/xzq/connectplay-paired-large-forcing-survivors-v1-20260906-controller-r4
/home/amax/xzq/connectplay-paired-large-forcing-survivors-v1-20260906-run-r3
```

它对 338 个九目标核心和 412 个十目标核心全部先做同构归并，再对所有不同原类型进行有界强迫树最小化，最后检查旧联合流程留下的 16 个模型。这样不会漏掉原族不命中、删目标后才命中的类型。每个 screen 和 minimization 结果都通过新硬链接发布；额度或小时窗口中断后只计算缺失项。语义复核已确认旧联合流程没有在 fresh model 上重新扫描完整 267 类，因此这 16 个模型不能再称为 267+404 全库生存者；其中 5 个已被旧 267 类重新命中。它们仍可作为定向挖掘样本，但任何新 SAT/UNSAT 结论必须由修复后的全库分离循环产生。

截至 16:43Z，750 个 screen 均已落盘，同构后有 739 个不同原类型，5 个不同原类型直接命中；10 个重复 canonical 类的 hit-set 已逐一比较且无差异。前两个候选均未删除目标，分别为九目标、6 手、25,458 节点和十目标、7 手、826,428 节点，二者都只命中旧模型 11，并已分别通过独立 source/attack/tree/minimality/hit 冷审。修复后的 267+404 与 267+404+2 两条全库 fresh-model 运行均得到 13 SAT、3 UNSAT；后者逐例审计汇总 SHA-256 为 `71c2d8d512f4888c52ba2b0e5cfac729c7a620018f94991c06b4106c37de448e`。两个大类型改变了分离路径但没有增加 UNSAT。当前只沿每个原类型的一种确定性贪心删除顺序，因此还没有穷举所有互不包含的最小子族；单个模型命中也只排除当前 witness，不能直接推出该几何 case 为 UNSAT。此处当时依赖新 404 库的结论现已随 full404 主审和终审通过而升级为已接受的结构性结论。部署记录为 `certificates/defense-paired-safe-transport-v1/large-type-followup-v1/deployment-amax77-r1.json`。

## 当前证明边界

七子防守尚未解决。当前最强结果仍是全局覆盖 11/12、宽 11 交替对角模型及任意有限角周期的
不安全性闭包，以及旧 267 类型与新 404 类型的联合细化。周期 1、2 的显式枚举及一般 `2p/p`
计数、三种两角反射轨道和目标单调性合并记录为
`certificates/defense-strip-corner-pairing-v1/width11-all-finite-corner-periods-closure-v1.json`，SHA-256
`8b6a8a58e15e8322794c80df6acdd73c06370521947fd38b77ee723b006dd963`。它只排除固定 width11×4
分块、这些最大交段目标和块内独立应答，不排除跨块耦合或全局防守。所有 `unknown` 或资源停止的
DFPN 结果都只是未决，不能当作反例或证明。

## paired exact24 终态与恢复入口

raw1410 的 9 个 fresh SAT 已在 cycle 17 全部闭合，不应再启动 cycle 18。最终不可变入口为：

```text
certificates/defense-paired-safe-transport-v1/raw1410-fresh-exact24-v1/
  cycle-17-exact24-r1/
  cycle-17-exact24-cold-audit-r1/
  cycle-17-full1447-r1/
  final1447-r1/README.md
  sealed-collection-final1447-r1/manifest.json
```

最终清单 SHA-256 为
`84107e195a17b1c9c0c2b97edfd0fd6e5ac3f61e98b5ef98b64e322761a195f2`；513 个 content-addressed
对象、15,354,738 字节均已重新计算长度与 SHA。最终 library/job/summary/audit 分别绑定为
`e0c2246c33c33642bf04e28d3fba298c4ce3e1517cea51d29998a6933b0a9ba7`、
`9c9a09313b03f5f7746e1ca6beb3a59ad3ac3d77515cefbfabef0e0d3a3ff847`、
`f487c52fcc1d5826fc35d92e73d8b36d93aab9f85fa8cb9b0ed96ad741b29f51`、
`cef539f408df961b52354dc7d5998ab8d3707aed09fce3e3228234092d9d65db`。

恢复时先只读核对上述五个哈希和 manifest 内的 513 个对象。数学状态是 37/37 fresh exact24
攻击均完成冷重放、1,447 类闭包对原 9 个 survivor 为 0 SAT / 9 UNSAT；合并旧前沿后为
0 SAT / 61 UNSAT。依赖分拆是 33 项 core 不含 `new404`、28 项 core 含 `new404`。full404
独立完整冷审与终审均已通过并绑定 exact1447 使用的目录身份，因此后 28 项现为已接受的结构性
UNSAT。恢复时以 `full404-final-acceptance-collection-v1.json` 及其 SHA-256
`f79d39a2e450ef6ca5dbb9cbe497f4130299eb3ca760525af636d2e17efbec17` 为状态升级入口。
该 0/61 结论不等于精确 LocalGame 防守、全局 G7 防守或 G7 不可能性证明。停止的
alternative-core v3 含 `unknown_limit`，没有加入库，也不能在恢复时补记为攻击类型。

## ECP11 远端 r2 与只读恢复

ECP11 的本机 4 GiB prototype 是 `unknown_memory_limit`，没有证明。第一次远端 r1 启动因
`/usr/bin/python3` 实际为 Python 3.8 而被 guardian readiness 门禁拒绝，**0 条 lane 启动**；
以下 r1 路径保留但不得删除、修改或重启：

```text
/home/amax/xzq/connectplay-ecp11-pairing128-r1
/home/amax/xzq/connectplay-ecp11-pairing128-run-r1
```

正式 r6 使用全新路径：

```text
/home/amax/xzq/connectplay-ecp11-pairing128-r2
/home/amax/xzq/connectplay-ecp11-pairing128-run-r2
```

冻结 manifest SHA-256 为
`7c8db8efb8fcbaadb5a80e2458cfcdcc87d0a546c45d558d5ec51ddf22e3ee79`，本机递归精确树 audit
为 `a0f58f46356be930aabd3f37101872e12e81150a3fd2fd659cf6a873b9aec00e`，部署回执为
`f02c9b0f8492ca0f4b9074934d601218dfa7bad2217cb7b40e775fc477ae93b8`。全链 Python 固定为
`/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12`，SHA-256
`d778d0b551287fb5f06c4464f78b616c086f8d42e94d8cfc209b12324cf937a1`。

2026-09-06T19:08Z 的启动身份如下；恢复时以 PID 和 start_ticks 同时核对，不能只看 PID：

| 角色 | PID | start_ticks | CPU | nice | PPID | AS 上限 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| controller | 2607544 | 141931728 | 6 | 19 | 1 | unlimited |
| guardian | 2607551 | 141931732 | 0 | 19 | 1 | unlimited |
| lane seed 0 | 2607557 | 141932353 | 2 | 19 | 2607544 | 192 GiB |
| lane seed 1 | 2607558 | 141932354 | 3 | 19 | 2607544 | 192 GiB |
| lane seed 8 | 2607559 | 141932354 | 4 | 19 | 2607544 | 192 GiB |
| lane seed 2^64-1 | 2607560 | 141932354 | 15 | 19 | 2607544 | 192 GiB |

独立 guardian 监视 controller heartbeat、128 GiB 全局内存底线、100 GiB 磁盘底线和六个 SMT
兄弟，22:07:55Z 开始截止收口，22:08:00Z 前最终 SIGKILL 精确注册 lane。不要在当前 PIDs
消失后重启同一 revision。只读查看 `preflight.json`、`events.jsonl`、`guardian-events.jsonl`、
`lane-*.lifecycle.json` 和 `summary.json`；terminal 只有在 Python-int exact raw-target replay
通过后才成为结论。

本机 `connectplay-ecp11-amax77-readonly-watcher-v3.service` 仅从上述两个 r2 远端路径只读抓取，
写入
`certificates/defense-strip-edge-coupled-v1/amax77-readonly-watcher-v3/live-v3`，并在 22:15Z 写
`manifest.json`。watcher acceptance/deployment SHA-256 分别为
`799644a6f9282f28a84e99771538639552a990ddd6c466d3784009173466aa43`、
`45a45f20a652d770bce788997f12a829855a6e260d2a89384d2e34ba0b8c81d5`。它会自动保存 events、
registration、lifecycle、summary 和不超过 256 MiB 的 native 输出；更大的 native 文件仍只在
远端保存。

独立的 `connectplay-ecp11-proc-progress-v1.service` 固定本机 CPU3、nice19，仅通过只读 SSH
读取四条 lane 的 exact PID/start_ticks 对应 `/proc` 字段和上述 r2 输出元数据；单轮 SSH
超时 20 秒、返回上限 64 KiB、间隔 120 秒，远端零写入，22:15Z 自动封存。acceptance 和部署
记录分别位于
`certificates/defense-strip-edge-coupled-v1/amax77-proc-progress-v1/acceptance/acceptance-v1.json`
与 `certificates/defense-strip-edge-coupled-v1/amax77-proc-progress-v1/deployment-v1.json`，SHA-256
分别为 `f2f58a345e86a0fb326f04bb252686eaec9d244f96e11ab4c6bd932655a65d86`、
`82c59ee1eb9280959ebc095d27e069753c55780f1b064f40af8dd55bd0213614`。live 快照写入
`certificates/defense-strip-edge-coupled-v1/amax77-proc-progress-v1/live-v1`；它只提供资源/CPU
部分进度证据，不能替代 terminal 证书。
