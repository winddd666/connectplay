原始 192 项矩阵现已全部完成并通过证书与物理覆盖核验，全部保持 11/12，没有产生覆盖改进。这是已声明启发式预算内的结果，不是最优性结论。旧 30 项由独立 CPU 任务完成重放；余下 162 项于 UTC 2026-09-05 17:38:29 在 amax77 空闲 RTX 3090 上启动，18:07:57 完成搜索和核验，监督器正常结束。本轮始终使用旧库、130 静态策略、15 联合策略去重得到的 163 策略，未混入随后产生的 target 增强成果。

独立验证目录为 `/home/amax/xzq/connectplay-policy-cuda-partial30-verify-v1-20260906`。CPU 56、nice 19、32 GiB 地址空间上限、CUDA 不可见；监督器 4043951 和会话 4043952 已正常结束，整体 519.317 秒，exit 0，登记剩余成员 0。完整重放耗时 513.132 秒，并检查原始冻结源、输入和逐项原始编号。`independent-verification.json` 的 SHA256 为 `5a4cebbdc0768380613fc25a275934ca502e262cb14ed2c41a454b0491c522fe`；另用冻结原源码从物理父几何重新构造各周期，30/30 一致，`physical-parent-verification.json` SHA256 为 `60ce0015b48136aaec3089820ff3a4ee6e2702369e811b17324f0f9656641f53`。验证归档 SHA256 为 `a9417636e7fbd1edc57e764a5dd00bcd44ba08502d21c065faa0b959a5929b79`，13 个文件逐一核对。

新的分片 driver 在 3090 上先完成短验收，目录 `/home/amax/xzq/connectplay-policy-cuda-resume-acceptance-v1-20260906`：28 组 CPU/CUDA 完整返回值相同，旧库 256 重启正控通过，另以两份 256 重启正控检查新分片调用、原始编号恢复和父几何绑定，分别得到 176/192 和 352/384。CPU 57，监督器 4063316，会话 4063321，整体 7.821 秒，exit 0，剩余成员 0。验收源包 SHA256 为 `b623ab74e2a77cfe1db89e41fdfe12a5872951905f70efffb61ff21ef91c9eb5`，结果归档 SHA256 为 `7756ddd901cf4edaffd68f19814b9ec5f2d0f0b593f605f13d75fd779c639e11`，43 个文件逐项核对并确认原会话无存活成员。

续跑目录为 `/home/amax/xzq/connectplay-policy-cuda-resume-amax77-v1-20260906`。完整 192 项矩阵仍在 `inputs/case-matrix.json`，父文件复制至本批目录并保持原始字节 SHA256；`inputs/continuation-plan.json` 绑定原矩阵 SHA256、已完成编号、独立重放报告与短验收报告。没有给旧 CLI 虚构 resume 参数，采用两个显式输入分片：

| 分片 | 原几何编号 | 周期 | 原始 case_id |
| --- | --- | --- | --- |
| 00 | 7 | 1x2、2x2 | 30–31 |
| 01 | 8–47 | 1x1、2x1、1x2、2x2 | 32–191 |

各分片 seed 使用 `20260905 + 首项原始编号`，连续局部编号仍对应原批次随机种子。每项最多 65,536 重启、batch 1,024、4 轮、12 秒。driver 在同一 Torch 进程调用冻结 CLI，先设置 allocator fraction 0.15，约 3.6 GiB；每片结束后独立重放结果库和候选，并检查每项与原始物理父几何重复结构一致，写入 `results-part-*/original-case-map.json`。总 CLI 墙钟预算 4,400 秒，外部监督器覆盖全部初始化、核验和收尾，硬上限 5,400 秒。若受限退出，仅接受已保存并核验的结果，其余保留未完成。

正式 GPU 固定为物理 0 号 UUID `GPU-e0e646e4-056c-7895-96a3-2af4aeae34a1`。真实预检无计算进程、利用率 0、可用显存 24,123 MiB，RAM 1,026,044,821,504 字节，工作盘可用 316,471,910,400 字节。监督器从指定 CPU 56–63 中选取当时完全空闲的 CPU 56；监督器和 driver 均为 nice 19、单核、单线程。保留显存 16 GiB、RAM 64 GiB、工作盘 8 GiB，外来 GPU 任务出现即停止本任务已登记成员。所有缓存和临时文件均在本批 xzq 目录，既有 Torch 和 Z3 环境只读使用。

监督器 PID `4080956`、启动 ticks `132754544`；driver 的 PID/session/pgrp `4080961`、启动 ticks `132754598`。UTC `19:08:19.512898` 开始停止，硬截止 `19:08:29.512898`，即北京时间 9 月 6 日 03:08:29，早于总授权截止。部署快照确认两个进程工作目录正确、CPU 56、nice 19，driver 已进入首分片，stderr 为空。

正式源包在本机 `certificates/defense-policy-cuda-resume-amax77-v1/source.tar.gz`，SHA256 为 `e09824c0140e526226672098f8d68dccad88ae8b1ce605fbc11f0a33874dd0b2`，共 87 文件（其中 86 项受清单覆盖，另一个是清单本身）。部署和 driver 启动均逐文件检查；新 helper 和 driver 与已通过短验收的源码逐字节一致。算法、`search_policy_recombine.py`、监督器和 guard 继承首次正式源包 `6473d9acf73d4927f349a0f4507f6932880b5d26fc62e03e3fda041d059c3356`，没有复制随后变动的 `block_coverage.py`。本地分片测试 2 项通过，相关源码 Ruff 通过，冻结包 Python 源全部通过 3.11 语法解析。

最终 `campaign-result.json` 为 verified=true、complete_declared_scope=true，原始编号恰好 30–191，无重复和遗漏，SHA256 为 `0618d7f037689e3a3337ff13f34a5cfa828522aab07c3ef6c9928ba826dc7e2d`。driver 用时 1,765.515 秒，峰值 Torch 分配 146,555,392 字节；监督器整体 1,769.347 秒，exit 0，剩余登记成员 0。第一个分片的 30、31 号已于 17:50:23 完成独立核验，第二个分片随后完成另外 160 项。

完整结果、两份分片库、全部检查点和生命周期已通过 `tools/pull_cuda_research_artifacts.py` 接收。最终归档 SHA256 为 `c3b653f0b98ebcdec6d7ad4d7005534c63f06e15c62ba3d33a2c146c2fb768d5`，10,715 个文件逐项检查，另在 /proc 确认原会话没有存活成员。下载器通过 SSH 只读流式传输，没有在服务器新建归档或删除源文件。

本机重新拼接 30+162 的结果台账，逐项核对原始编号、文件 SHA256、来源几何、周期、覆盖数和基线倍数，并使用冻结原源码重新构造全部 192 项的物理父几何，全部一致。最终台账为 `certificates/defense-policy-cuda-resume-amax77-v1/complete-192-verification.json`，SHA256 为 `b1f7d9201846f22876f15720e8c6754f1d1bc80234481a0123f8d3e01d501ede`。原 192 项均为 11/12，后续探索应另冻结增强策略输入的新批次。
