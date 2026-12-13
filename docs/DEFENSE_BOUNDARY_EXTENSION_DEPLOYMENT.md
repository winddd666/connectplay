9 项边界扩展实验已于北京时间 **2026-09-06 00:41:03** 在 `amax77` 启动。所有文件、日志、缓存与临时文件均在 `/home/amax/xzq/connectplay-boundary-extension-v1-20260906`。完整几何、三个对照和成功标准见[准备报告](DEFENSE_BOUNDARY_EXTENSION_V1.md)。

部署使用已经冻结的 `deployment-source.tar.gz`，SHA-256 为 `2dbbfbc2be98a429e072afcbff9ef70232670da56bb9567544ee2e8fae361b36`，大小 34,527,888 字节。在服务器上核验压缩包并逐一核验了 40 份展开文件；另核验了 launcher、guard、批入口和配置的 4 份哈希。Python 为 `/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12`，版本 3.12.13；Z3 为 4.16.0，使用现有 `/home/amax/xzq/connectplay-round10-20260905` 包路径。32 格 residual 程序 SHA-256 为 `04e2a6a7b7b2f15587117676a72c6c4e53966f84fba347ea3cbebed5dfeabc69`，服务器上的两格原生正控通过。

启动身份如下，不能仅凭 PID 操作进程，应使用已登记的完整身份和 pidfd：

| 对象 | PID / session / pgrp | start_ticks |
| --- | --- | ---: |
| launcher 与 guardian | 3954710 / 3954710 / 3954710 | 132409928 |
| 已登记批入口 | 3954713 / 3954713 / 3954713 | 132409958 |

boot ID 为 `e54ff058-bbb3-49d4-baa4-a5be866519f4`，登记 UID 为 1000。批入口先进入 SIGSTOP 屏障，guardian 绑定身份后通过 pidfd 恢复。全部 case 进程及原生子进程保留在 session `3954713`，由 guardian 按完整身份动态登记。运行后再次检查了实际后代进程，均为 nice 19、CPU affinity `[1,2,4,5,6,7]`，工作目录均在此次新目录内。

6 个 CPU 在 launcher 的启动采样中均处于空闲。启动时 MemAvailable 为 1,055,530,856,448 字节，磁盘可用为 332,600,807,424 字节。所有工作进程继承 16 GiB 虚拟地址空间上限；此批没有 GPU UUID，`CUDA_VISIBLE_DEVICES` 为空。guardian 每 2 秒检查，内存余量低于 64 GiB 或磁盘余量低于 8 GiB 时只结束本批已登记进程。

本批总时限为 3600 秒。guardian 的开始结束时间为北京时间 **01:40:53.110516**，硬截止为 **01:41:03.110516**，早于用户授权的 08:59 / 09:00 截止；TERM 宽限为 5 秒。守护范围涵盖父证书读取和重放、局部搜索、证据生成、最终核验及批处理入口，不只是搜索函数的名义预算。

批入口为新增的 `tools/run_boundary_extension_batch.py`，冻结到服务器顶层 `batch.py`。以 6 workers 按 `[2,5,8,1,0,3,6,4,7]` 的顺序提交；前六项并行，实际开始日志可因线程调度交错。每项参数为 900 秒搜索、5,000,000 状态、45 秒局部预算、90 秒单原生调用上限、1000 轮、`--preserve gains`。这些约束保留各自的 4 个实际核心增益类；不固定核心或边界的局部应答。

批入口不让 case 新建 session，确保 guardian 能覆盖所有后代。它为每项保留独立 stdout / stderr、读取搜索入口的最终独立核验报告，并再次检查核验报告、摘要与压缩结果的 SHA-256 是否一致。逐项完成时写新的 `completed-NN.json`，全部完成时写 `results/batch.json`。unknown、round_limit、smt_unknown 或资源终止不当作不可守证明。

主要远端文件：

- `launcher.json`、`preflight.json`、`guard-config.json`、`guard-events.jsonl`：身份、资源、截止时间和守护日志。
- `installation-verified.json`、`deployment-manifest.json`、`launch-files.json`：部署核验与冻结源哈希。
- `logs/launcher.stdout`、`logs/launcher.stderr`、`logs/worker.stdout`、`logs/worker.stderr`：守护和批入口日志。
- `logs/case-NN.stdout`、`logs/case-NN.stderr`：各项入口日志。
- `results/batch-config.json`、`results/batch-events.jsonl`、`results/completed-NN.json`、`results/batch.json`：批状态。
- `results/case-NN/`：父绑定配置、事件、`witness-NNNNN.json.gz`、`best-NNNN.json.gz`、最终结果、核验和摘要。
- `exit.json`：launcher 结束后写出的最终退出原因及剩余成员数。

冻结启动文件哈希：

| 文件 | SHA-256 |
| --- | --- |
| run_guarded_research.py | `ba08707f6441063ea7408fe8ad4d135e19319bed7e32ff0f837d872037ce01ec` |
| guard.py | `8496f442e5406c2366c29fc6e2fd93a63e7724c095754f2f767ac1828002a6af` |
| batch.py | `7cef4f64ccae23548869888c2d80025c2ea0b0b40cd8ffe902bb7f82bfdf08da` |
| launch-config.json | `cd83baf55443d68dd4902ced7b429a2f9ef178e5766501c09168fe7b2caf2955` |

本机保留了同样的启动文件及配置，位于 `certificates/defense-boundary-extension-v1/guarded-deploy/`。远端启动记录、预检、守护配置、展开核验、批配置以及 00:44:27 的进度快照已复制到其 `remote-start/` 子目录。

00:44:27 的启动后核验显示全部 9 项已经启动，case-00、05、06 已到 1000 轮上限；case-05 有 4 个 unknown，其余多项已经得到局部正负证据。尚未观测到整体覆盖改善。guardian 的最新 reason 为 null，两个主 stderr 均为空，仍有约 971 GiB 可用内存和约 309.6 GiB 可用磁盘。部分项会先达到 1000 轮上限；这说明本轮有限预算已用完，不是几何或局部策略族的排除结论。

旧批现已收尾。最终 `exit.json` 为 `reason=completed, exit_code=1, successful=false, remaining_members=0`，耗时 2710.03 秒。case 00、03、04、05、06、08 完整结束并通过最终核验；case 01、02、07 因 `MemoryError` 失败。01 和 07 已写出结果后在重复终审失败，02 在搜索函数的返回前重复终审失败，没有最终 result。三者此前保存的逐份 witness 和 best 均保留；不能将缺失 result 补写为正常搜索结束，也不能把内存失败作为排除结论。

完整退出、逐项结果哈希、最终摘要与错误栈记录在本机 `certificates/defense-boundary-extension-v1/closed-batch-audit.json`。所有九项的已保存 best 都保持各自初值，旧批未得到整体覆盖改善。六项达到 1000 轮的完整结果没有证明同几何最优。

为补齐证据，2026-09-06 01:46:13 北京时间在新目录 `/home/amax/xzq/connectplay-boundary-recovery-v1-20260906` 启动了逐份独立核验。源码包 SHA-256 为 `b06929baecd63cd2b177bc185a5c335d86016959d3f5929a8add7e1c6318cc0a`，逐项核验 31 份冻结文件。launcher PID 为 4082590，受护 session 为 4082595，start_ticks 为 132801040；实际使用 CPU `[0,1,2,3,4,8]`、nice 19、每进程 16 GiB，仍保留 64 GiB 内存与 8 GiB 磁盘底线。

补核验 190 / 190 作业全部通过，覆盖 9 份 best、56 份局部正证明及 7732 份局部负证明，共 7788 份 witness。每份大正证明使用新进程，负证明按每批 64 份处理；逐份运行现有独立集合重放器，没有调整证明条件或提高内存上限。补核验 guardian 正常退出，`exit_code=0, successful=true, remaining_members=0`，耗时 553.87 秒。恢复文件明确 `search_status_reconstruction=false`，含义仅为完整恢复的证据池及已核验下界。

本机保存补核验 `remote-results/recovered.json`、`exit.json` 与 `remote-start/` 的部署身份和预检，均位于 `certificates/defense-boundary-recovery-v1/`。大证明仍在旧批原路径；新记录通过原路径、完整 SHA-256、实际 targets、状态数及独立核验报告绑定它们。
