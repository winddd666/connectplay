本实验转换已有 `residual-hypergraph-v1` 可守证书，不为新的目标族求解游戏。原件保持不变。`potential_compression.py` 先用原独立核验器完整重放原 DAG，然后只保留原有获胜方选择，在精确势函数充分条件成立的状态截断；对手的每个有效格及合法中立落子仍全部枚举。输出继续由未经修改的 `replay_wide_residual` 独立核验。

原证书、原目标族和输出证书有规范 JSON SHA-256；CLI 还绑定原压缩文件 SHA-256、选择器、原状态数、输出压缩文件和各实际源码 SHA-256。源文件在转换前后检查。旧 DAG 中即使位于新截断点之后的行也必须先通过完整旧核验，避免把无效原件误报为有效来源。所保留的每一行都保持原选择，源码 SHA 不能替代独立证明重放。

13 项测试在本机 CPU 0、1 上用 5.32 秒通过。对全部 32,768 个四格目标族，先取得旧 residual-v1 完整证明并与旧 labelled `LocalGame` 真值比较：所有可守族转换后独立核验，所有攻击证书被可守转换器拒绝。另测试 96 个随机六/八格、32 格最高位与中立格、Maker / Breaker 的势函数等号、漏掉中立应手、修改 side / targets / choices / 状态数与压缩文件 SHA，以及故意把剪枝条件改成恒真；独立输出核验器拒绝过剪。测试目录为新显式 `certificates/defense-potential-compression-v1/pytest-basetemp-run01`，旧文件未清理。

第一份真实正控由 target 线协调提供：24 格 `s118-c00498.json.gz`，压缩源文件 1,270,563 字节，SHA-256 `fe1d226fe2a55986b9851c31bb7e3a8a84e1e1c5c74bc4f8b45f2c9378eb2bfd`。本机限定两个 CPU、119 秒总上限，实际 64.84 秒、峰值约 387 MiB 完成原重放、转换和新重放。

| 形式 | reached states | choice rows | gzip 字节 | 独立重放秒 |
| --- | ---: | ---: | ---: | ---: |
| 原 residual-v1 | 265,939 | 225,055 | 1,270,563 | 22.707 |
| potential64 | 247,770 | 158,477 | 970,451 | 22.152 |
| 追加 pairing64 | 107,576 | 71,225 | 957,464 | 10.895 |

纯势函数仅减少 6.8% reached states，减少约 23.6% 压缩文件体积，重放时间差异很小；大量势函数叶出现在旧 DAG 的末端，尚未解决重放瓶颈。转换自身耗时 15.38 秒。输出位于 `certificates/defense-potential-compression-v1/real-control-s118-c00498/`，压缩证书 SHA-256 `909ea13af4f16a12685f4085df4ffc9abaae9b2ab9c671ba81c3a1a2b73881b9`。

配对叶由 root 独立实现和审计，再在这个完全相同的 potential64 证书上实测：19,756 个已核验配对叶，reached states 再减 56.6%，新重放约快两倍；转换耗时 10.58 秒。root 的 14 项测试包含四格全集及 256 个随机六/八格。新证书位于 `certificates/defense-pairing-residual-v1/real-control-s118-c00498/`，SHA-256 `c228d93f46df112951e118ede3266c0f1f2f2c9d576849523c975239eb9f3012`。两工具 gzip 压缩级别不同，字节数用于报告实际保存开销，不能单凭它比较证明结构。

新有界批使用一个旧 28 格已证库策略作完整流水线正控，再选新边界 28、30、32 格各一份大正证书依次作 potential64 和 pairing64 转换；配对转换最多 128 个静态配对搜索节点 / 状态、600 秒和 5 百万 reached states。转换超限只保留已核验的上一版本，不产生新的不可守结论。同时用每题全新进程和新 `BoundaryPolicyManager` 冷重放九份已结束边界结果，并分块重放保存的 3,872 份负见证。

三批先前实验全部正常结束：basic strip session 4144949 用 271.966 秒，DFPN session 4165976 用 418.782 秒，boundary followup session 4110287 用 3476.695 秒；均 `successful=true, exit_code=0, remaining_members=0`，另扫描 /proc 确认没有这三个 session 的成员。三份冻结包及 45 / 52 / 35 份 payload 哈希均保持匹配。basic / DFPN 的 91 份结果文件已下载并按远端哈希核对，所有五份已决完整证书在本机独立重放通过；全部 unknown 保持未决。边界 62 份小元数据与压缩结果已下载，79 份正见证和 3,872 份负见证按保存事件逐文件核对 SHA；大原始证明未批量解包下载。

边界新 79 份可守目标元数据位于 `certificates/defense-boundary-followup-v1/new-safe-targets.json`，40,314 字节，SHA-256 `9cc64530a6b3bfeac429ff01968208869f6f52350c3062a9c7456e8d588b878d`；九项分别 16、3、2、10、16、3、12、15、2 份。它们未提高各项保留 G 后的最终覆盖。target 线已接收该小快照作独立容量计数，无须读取大证明。

29 作业的新批于北京时间 2026-09-06 **03:42:45** 启动。目录 `/home/amax/xzq/connectplay-potential-compression-v1-20260906`，launcher PID **36982**，受护 session / PID **36983**，start_ticks **133500182**。CPU 4、5 实测忙，launcher 从 0–8 再选择空闲的 **[0,2,3,6,7,8]**；nice 19，每进程 16 GiB，6 workers，无 GPU。预检 MemAvailable 为 1,056,461,090,816 字节、磁盘余量 306,505,125,888 字节；64 GiB / 8 GiB 底线继续生效。开始结束时间 **04:42:35.350241**，硬截止 **04:42:45.350241**，早于本轮 08:30 要求。

冻结包为 `certificates/defense-potential-compression-v1/deployment-source.tar.gz`，303,809 字节，SHA-256 `a6fc0f132381666fa426853c23191b74dde7cf42e1ed53c3fb27d72c37066b9a`，70 份 payload 加清单共 71 文件；13 个主要外部输入在启动前逐一核验。matrix SHA-256 `06c6638cf0f65a49a81b1b3d6f0cdf619970a3a55a17e263b55c8ad7cb9e9dd8`，launch-config SHA-256 `46c86873d6665cacd981c425692ee39128ee4e489811dfe773e1c7ad6dc8e174`。采用 root 加固报告字节绑定后的 pairing CLI，SHA-256 `ae70a5c1fb91674a476567a9d71cd40f42aebf2bfcb53a9a5253f7894c5d934e`；完整小流水线正控与负见证重放在新目录通过后才冻结。旧 basic / DFPN / compression 快照均未修改。

03:45:32 启动后检查确认全部 70 份 payload 未变，所有在跑进程的目录、CPU、nice 和地址空间限制正确，stderr 为空。旧 28 格控制证书从 45,140 状态压到 potential64 的 41,437，再到 pairing64 的 12,111；独立重放耗时分别 2.017、1.986、0.692 秒。四份实际代表的源状态数分别为 45,140、1,938,979、4,154,492、4,702,555。证据和身份记录为本机 `deployment.json`、`postlaunch-audit.json`；大代表转换和全部冷终审此时仍在运行。


04:02:10，四份代表已全部完成新旧证书的独立核验；以下时间均来自同一台服务器同一批：

| 代表 | 原状态 | potential64 状态 | pairing64 状态 | 原重放秒 | potential 重放秒 | pairing 重放秒 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 旧库 28 格 | 45,140 | 41,437 | 12,111 | 2.017 | 1.986 | 0.692 |
| 新 28 格 | 1,938,979 | 1,871,596 | 728,815 | 100.946 | 105.224 | 45.057 |
| 新 30 格 | 4,154,492 | 3,839,781 | 1,422,234 | 234.335 | 226.263 | 97.955 |
| 新 32 格 | 4,702,555 | 4,514,069 | 969,970 | 299.713 | 309.320 | 78.243 |

纯 potential 转换稳定降低 choice 行数和压缩文件大小，但对 reached states 与重放时间的改善较弱；新 28 和 32 格甚至略慢。配对叶把三份大证书的原状态数分别降低 62.4%、65.8%、79.4%，原重放时间减少到约 44.6%、41.8%、26.1%。这支持在后续大量重复重放时使用已独立核验的 pairing64 证书。一次性验证还要支付转换成本，不能把表中的重放加速当作完整转换流水线加速。

最大 potential 转换峰值为 7,718,924 KiB，最大 pairing 转换峰值为 3,623,952 KiB，均在 16 GiB / 进程的守护限额内。三份大代表最终 pairing gzip 分别为 7,741,882、18,047,265、12,583,142 字节。完整输入、输出与结果报告 SHA 列于 `representative-comparisons.json`；远端原件及两种压缩输出全部保留。

此时 3,872 份保存负见证的 16 个分块已经全部独立核验；九个边界最终结果的冷审还有五项在运行。正负证据分开处理，搜索中的 unknown 仍然是未决，不计入已排除目标族。


最终 29/29 作业全部通过，guard 正常结束：`exit_code=0`、`successful=true`、`remaining_members=0`，实际 1,615.301 秒，另扫描 /proc 确认 session 36983 无成员。全部 70 个冻结 payload SHA 保持匹配。九份最终边界结果的冷审合计重放 91,957,562 个策略状态；79 份新 safe 和 3,872 份负见证与原冻结清单逐路径、逐 SHA 对齐，负见证合计 565,597 个重放状态。九项全部保留原要求的 G，51 个 unknown 仍保持未决。

170 份小元数据和 8 个压缩证书已收齐至 `completed-20260905T201018Z/`，证书总计 95,010,669 字节；传输保持 gzip，没有在本机重复解包数百万状态原始 JSON。每个复制文件与远端 SHA 一致；还独立核对了 pairing 输入 SHA、其归档的原验证报告字节 SHA、potential 输出 SHA，以及两工具实际源码与冻结 payload 的绑定。来源与两种新格式证书全部保留。

最终验收为 `certificates/defense-potential-compression-v1/final-audit.json`。汇出清单 SHA-256 `a9e5ad6f750755a217989c97f42f0b95efdd39262c5d78c4015be317d8d67575`。这些结果支持压缩重复验证成本；它们没有改变原游戏的可守目标族，也没有产生新的覆盖提升。
