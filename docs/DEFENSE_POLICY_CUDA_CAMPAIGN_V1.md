原始 192 项 GPU 策略重组现已全部完成，均为 11/12。首批曾因外来 GPU 任务出现而自动让位，完成编号 0–29 的 30 项；后续独立 CPU 重放和物理父几何绑定通过后，编号 30–191 的 162 项已在另一张空闲 3090 上完成并核验。最终交接见 [DEFENSE_POLICY_CUDA_RESUME_V1.md](DEFENSE_POLICY_CUDA_RESUME_V1.md)。原始任务为 48 种既有几何分别扩展 `1x1`、`2x1`、`1x2`、`2x2`；这些启发式结果不提供最优性结论。以下保留首批部署和验收记录。

远端目录为 `/home/amax/xzq/connectplay-policy-cuda-campaign-amax77-v1-20260906`。监督器 PID 是 `3954157`，启动 ticks `132398281`；唯一 driver 的 PID、session、pgrp 均为 `3954162`，启动 ticks `132398332`。两者在部署后的 `/proc` 快照中都为 nice 19，工作目录均为上述 xzq 目录。监督器将整棵任务限制在启动时实测空闲的逻辑 CPU 0，PyTorch、OpenMP 和 BLAS 线程数均为 1。

GPU 固定为物理 4 号卡 UUID `GPU-0436467a-72c8-252a-1471-841deb75d0c8`。正式预检时没有计算进程、利用率为 0，显存可用 24,079 MiB。driver 在同一 Python 进程内先设置 `torch.cuda.set_per_process_memory_fraction(0.15, 0)`，约 3.6 GiB 的 allocator 上限，然后直接调用冻结 CLI；没有另开不受此上限约束的 Torch 子进程。外部守护保留至少 16 GiB 显存、64 GiB 可用系统内存、8 GiB 工作盘空间；出现其他进程使用这张 GPU 或不足余量时，只停止本任务已登记的会话成员。

正式批于 UTC `2026-09-05T16:39:06` 启动。独立硬上限 5,400 秒，UTC `18:08:56.853198` 开始 TERM，最迟 `18:09:06.853198` 结束，即北京时间 **9 月 6 日 02:09:06**，早于总授权的 09:00 截止。每项搜索预算 12 秒，最多 65,536 次重启，batch 1,024，4 轮坐标更新。CLI 墙钟预算为 4,400 秒，为最终独立重放和产物清单留出约 990 秒；外部监督器仍是覆盖初始化、证明检查和整批收尾的硬截止。

输入有旧 `new-library`、130 份静态组合策略、15 份联合 DAG 策略，以及 48 份已有几何的已证基线。CLI 会按其既有目标集合规则去重，最终实际策略数量应读取 `results/config.json`，不能把原始输入数量相加冒充去重后的库大小。每个几何父路径都已改为本批 xzq 目录下的实际文件；源包清单同时保存原始项目相对路径和原文件 SHA256。`inputs/case-matrix.json` 冻结全部 192 项及父文件绑定。

核心算法及监督器来自已经通过 A800 验收的冻结源包 `6445b40c88b642809970bbf1093ccb1c6db411080c2a9bceef41a1226f1128ec`，没有复制正在开发的 `block_coverage.py`。正式部署包是本地 `certificates/defense-policy-cuda-campaign-amax77-v1/source-v2.tar.gz`，SHA256 为 `6473d9acf73d4927f349a0f4507f6932880b5d26fc62e03e3fda041d059c3356`，36,730,811 字节、81 个文件。部署前逐文件复查了 `source-manifest.json`，driver 启动时又重新验证相同清单。

可用的既有环境是 `/home/amax/xzq/time-series/.venv/bin/python`：Python 3.11.13、PyTorch 2.6.0+cu124。Z3 4.16.0 从既有 `/home/amax/xzq/connectplay-round10-20260905` 只读导入。没有安装依赖，也没有修改这两个既有目录的环境。因为旧包使用 Python 3.12 的两条坐标类型别名，新包只将 `game.py` 中 `type Point = tuple[int, int]` 和 `type Direction = tuple[int, int]` 改为普通别名赋值，以兼容 3.11；算法未改。新包所有 Python 源均通过 Python 3.11 语法解析，精确源哈希与两条兼容改动写入清单。

在正式批之前，已经在同一张 4090 上完成新的短验收：

| 批次 | 结果 | 整体生命周期 |
| --- | --- | --- |
| `connectplay-policy-cuda-amax77-acceptance-v1-20260906` | 在导入阶段因上述 3.12 类型别名语法退出，未进入 CUDA 测试 | 2.792 秒，exit 1，登记会话无遗留成员 |
| `connectplay-policy-cuda-amax77-acceptance-v2-20260906` | 28 组 CPU/CUDA 完整返回值全部相同；256 次旧库重启保持 176/192，独立核验通过 | 5.137 秒，exit 0，登记会话无遗留成员 |

v2 短验收峰值 Torch 分配为 9,332,224 字节。v1 失败是环境兼容问题，不是数学反例。v1、v2 的源包、完整日志、正控结果、结束后会话检查和逐文件清单均已下载至对应 `certificates/defense-policy-cuda-amax77-acceptance-v{1,2}/downloaded/`。下载后分别核对 13 和 24 个清单产物的 SHA256。v2 源包 SHA256 为 `9a7fc7714f8e56626004fe112626768f4f954b3f3dee18e0afc3129c8a8b615d`；v2 结果归档 SHA256 为 `e8ef9156dcbf0303af132eac0448551a06e1929e4cb826dec0fdd13af5528462`。

本次最初预定使用 amax78 A800，但准备时 `/home` 可用空间为 8,589,819,904 字节，已经低于 8 GiB 底线 114,688 字节。因此没有向该机复制此批输入或启动新 GPU 任务；root 明确改派到 amax77。复制服务器文件并保留原件不会释放原盘空间，没有采用删除或清理来腾挪空间。

跟踪正式批时读取以下文件：

- `driver-lifecycle.jsonl`：driver 开始、搜索结束、独立核验结束或失败；首次快照已确认 driver 正常开始且无 stderr。
- `results/config.json`、`results/case-*.json`、`results/summary.json`：实际去重库、逐项已复查候选及覆盖、完成范围；初始化重放结束后才开始生成这些文件。
- `independent-verification.json`、`campaign-result.json`：结束时重新读取共享证书库与每份结果，逐项核验；若未完成 192 项，明确保留未完成状态。
- `artifact-manifest.json`：driver 对静态输入及结果逐文件取哈希；实时监督器日志还需要在最终退出后补取一次清单。
- `guard-events.jsonl`、`exit.json`：时间或资源停止原因、真实退出码和已登记成员是否全部结束。受限停止、失败或未提高覆盖都不是最优性证明。

部署快照已下载并逐文件核对，位于 `certificates/defense-policy-cuda-campaign-amax77-v1/deployment-snapshot/`；快照归档 SHA256 是 `aff464205adc7205215c578452da461fd8da162c4f4a1d595be2ef1b9d4eb6a5`。UTC 16:45:57 守护检测到外来 PID 3972744 占用 GPU 4，结束本任务登记成员；16:45:59 完成，`exit.json` 为 `gpu_resource_stop`、exit -15、412.216 秒、剩余成员 0。没有向外来任务发送信号，也没有在 GPU 4 重启。本批最终归档 `final-artifacts.tar.gz` 的 SHA256 是 `e8f3a5fe0dcb05915a3faca6fe25d8c40cb42c74bfa070c0c681859291c8e36d`，已下载并逐项检查 1,996 个文件，额外检查原会话无存活成员。原始未部署草稿、失败验收和所有旧证据均完整保留，没有删除任何文件。
