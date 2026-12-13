# 七子防守：20:40 UTC 接续记录

2026-09-06 20:36 UTC 实测周额度剩 **4%**，进入停止扩展、整理交接阶段。计算授权仍止于 **2026-09-06 22:08 UTC（北京时间 9 月 7 日 06:08）**。G7 全局问题未解决。

## 新完成的成果

full785 修复复查及独立终审已经完成，123/123 个案的 proof、audit、lifecycle 连续且相互绑定：**117 structural SAT / 6 structural UNSAT**，其中 triple 为 108/5，four 为 9/1。117 个 SAT 均绑定完整类型库的终态重扫；6 个 UNSAT 绑定个案审计和来源类型库冷审。246 个来源绑定、12 个顶层依赖和三项篡改负控通过。SAT 只表示结构筛查存活，不是 LocalGame 可守；123 项也不是全部研究前沿的普查。

- 最终 manifest：`certificates/defense-four-batch-forcing-incremental-v1/full-union-repair-v1/finalizer-run-v2/manifest.json`，SHA-256 `5830a3bf6132f62767aec90b64cfa740b70dd273238e03a69cfb72edbb3c1993`。
- 正式终审：同根目录 `terminal-acceptance-local-v2/acceptance.json`，SHA-256 `8412d526aa045e3bc331f47f962f5e39be1bcfcf7f729dc643703e577aed2962`；说明在同目录 `NOTE.zh-CN.md`。更早的 local-v1 保留，正式入口是 v2。
- novel235 混合终审仍有效：`certificates/defense-novel-structural-forcing-v1/cached-terminal-audit-v1/run-local-r2/audit.json`，SHA-256 `401ddf9881507cbd68d905f40a080962c60f68139a90331a4c8790b38b08f53b`；235/235，186 SAT / 49 UNSAT。234 项来自原 checkpoint 的验收链，最后一项来自独立验收的精确 incidence 缓存检查器。

## 网络中断与计算状态

20:27 UTC 起，对 amax77 的 SSH 连接连续超时。ICMP 单次探测亦未收到响应，不能据此判断主机是否关机、搜索是否结束或是否产生结果。最后一份成功的 ECP 进度观察为 **20:26:02 UTC**：四路都在运行，RSS 分别约 139.36、139.20、139.31、136.41 GiB，尚无最终输出。本轮未向远端计算进程发送任何停止或重启信号。

原 ECP 结果/进度观察器在首次 SSH 错误后退出并封存了已有快照。这是本轮发现并修复的恢复缺口。现已启动以下独立本地 systemd 服务，遇到 SSH 错误会间隔 15 秒重试；文件完整性错误仍立即拒绝，重试不会延长授权。

| 当前服务 | 输出（相对项目根） |
| --- | --- |
| `connectplay-ecp11-xzq-retry-results-v1.service` | `certificates/defense-strip-edge-coupled-v1/amax77-readonly-watcher-v3/live-xzq-retry-v1/` |
| `connectplay-ecp11-xzq-retry-progress-v1.service` | `certificates/defense-strip-edge-coupled-v1/amax77-proc-progress-v1/live-xzq-retry-v1/` |
| `connectplay-four-v4-controller-metadata-v1.service` | `certificates/defense-goal-runtime-v1/four-v4-readonly-recovery-v1/live-v1/` |

20:39 的核实中，前两个新服务分别为 PID 1140684、1140686，均 active/running；已记录 10/11 次网络错误，尚未取得恢复后的首份快照。这些服务不消耗模型额度，只读回收截止 22:15 UTC。ECP 服务另有本地 systemd 最晚约 22:16 UTC 的运行上限。网络恢复后应检查新目录 snapshots、transport-errors.jsonl 和最终 manifest，不能把“服务运行中”当成“远端结果已取回”。

ECP 原生搜索表仍只在内存中，不能用日志或资源快照恢复。服务器崩溃、资源限额或最终停止都可能损失未完成搜索状态。

## 尚未执行的目录修复

本轮发现三个旧调度进程的 cwd 为 `/home/amax`。其中 r9/r10 的 supervisor、runner 和 ProcessPool 也继承该目录；novel 审计子进程和全部 ECP 进程的 cwd 在 xzq 内。现有证据路径均指向 `/home/amax/xzq`，但这不满足用户对工作目录本身的要求。修复仍待连接恢复，不能声称已经完成。

已准备两个相互独立的修复方案：

1. novel：已有 235 项混合终审完成，但原审计还在计算最后的 173 号。新增 pidfd 接管守卫可以保留该审计，在新守卫 ready 且独立核验后，仅停止旧 controller 的精确身份。代码 `tools/adopt_novel_last_audit_xzq_pidfd.py`，SHA-256 `f3fccb3969dd04614d625da0b975048b346d64ae35122f9c1aea86f853882313`；绑定原守卫源码 `7411a4130c00c9190014b4f3888501969308eedc94bc7edece2c5d532af53a5a`。两份源码已上传 `/home/amax/xzq/connectplay-novel-adopt-code-v1/tools/` 并核对哈希；之后的配置/启动 SSH 请求在连接阶段超时，尚未观察到接管 ready。恢复后先检查是否存在 config/launch/ready，不能盲目重试创建路径。
2. r9/r10：`tools/migrate_four_controllers_to_xzq_v2.py`，SHA-256 `22960a5dcbfe2e01903b6babf6d3a7086a0ef3e83b42fb2205d8cc4ffe17b82d`。按精确 PIDFD 停旧计算，保存全部已完成个案，重排剩余任务，在新 xzq 目录里续跑；在途个案可能重跑。独立守卫 `tools/guard_four_cwd_migration.py`，SHA-256 `4c5657ad212341d2ea1c106fc761a316fa94d066e989b7449eec6d3d9beb7910`，绑定新 supervisor、runner、worker、controller，保证资源门槛和截止收口。v2 及该守卫目前仅在本地，未上传、未执行。

早期 four 迁移 v1 只完成只读 plan-only，未执行。它的代码审查发现阻断项，**不能 apply v1**。正式 v2 的静态复审有条件通过；审查记录为 `certificates/defense-goal-runtime-v1/remote-cwd-repair-v1/migrate-four-controllers-v2-review.json`，SHA-256 `8d6d65d59598387731ed56a7e046a72f91467865a1ab2f168b07d88b83a58c46`。

v2 绑定的是 20:13 核实的 g03、21:00 截止窗口。连接恢复后必须重新通过 plan-only、PID/start_ticks、来源事件、部署哈希、资源、新路径与 ready 门禁。21:00 后旧 PID 很可能变化，此脚本应拒绝；不得绕过断言或复用半成品输出。只有全部新身份及独立守卫 ready 验证通过，才能称迁移完成。若超过 22:08 UTC，原授权不再允许启动计算。

## 接手次序

1. 读取本文和本轮 `network-interruption-handoff-v1/observation.json`；它们补充此前 V9-r2 和 quota-handoff 增量包，旧文件保持原字节。
2. 先检查自动重试是否已经获得新快照。连接恢复时先核实原进程及原输出，再决定是否仍需要、是否仍允许执行目录修复；观察超时不是重启依据。
3. 优先收集 ECP 的 native/lifecycle/summary/guardian-final，以及旧增量控制器已封存的 checkpoint；仍将 UNKNOWN 保持为 UNKNOWN。
4. 本轮 full785 新终审和修复工具的远端备份受网络中断影响，先在本机完成不可变归档。上一轮 284 文件的增量包已在 amax77 回读验证；本轮不能沿用那条 receipt 冒充新文件也有远端备份。

恢复基础清单的只读校验：

```sh
cd /home/xzq/projects/connectplay
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/build_defense_continuity_v9_r2.py --verify
```

仅使用 amax77，远端工作目录必须在 `/home/amax/xzq`，不挤占既有任务，MemAvailable 至少 128 GiB，保留 100 GiB 磁盘空间，不执行删除命令。额度到 2% 时停止新的模型驱动探索，继续依靠已部署、已受期限约束的后台服务保存结果。

## 本轮不可变归档

本轮新增证据保存在 `certificates/defense-goal-runtime-v1/network-interruption-handoff-v1/`：`manifest.json` 逐项记录文件哈希，`evidence.tar.gz` 保存对应字节，`verification.json` 是独立回读校验记录。该增量包包含 full785 完整已终止运行的产物、正式终审、目录修复的准备代码与审查、网络重试部署记录以及本文。它补充原有工作区和旧增量包，不是整个研究项目的独立备份。网络尚未恢复，远端备份仍待完成。

```sh
cd /home/xzq/projects/connectplay
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/verify_network_interruption_handoff.py
```

20:46 UTC 再次读取额度仍为 4%，三个本地回收服务仍 active/running。不要通过修改已经绑定哈希的文件更新状态；后续观察另建文件。模型会话停止并不负责停止这些已独立运行的服务，但本机或服务器关机、网络中断、进程错误仍会影响回收。已完成证据可以续接，ECP 尚未结束的内存搜索不能据此保证续跑。
