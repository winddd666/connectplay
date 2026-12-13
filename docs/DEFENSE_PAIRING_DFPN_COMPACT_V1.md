# DFPN 紧凑转置表，版本 1

`tools/local_game_pairing_dfpn_compact_bytes.cpp` 只替换 pairing DFPN 的转置表表示。搜索递推、状态规范化、分支顺序、配对叶、势函数叶、输出协议和残余证明格式均保持不变。旧冻结实现和二进制继续保留。

旧实现把包含 `vector<uint64_t>` 的完整 `State` 存入逐节点 `unordered_map`。紧凑实现把条目放入稳定的分块容器，以 32 位条目编号构造开放寻址索引，并把每个状态的边集合连续写入字节 arena。规范化状态使用稠密活跃顶点编号，因此每条边按该状态实际需要的 1–8 字节保存。哈希只用于定位候选槽；命中仍逐边解码并比较完整状态，哈希碰撞不会被当成同一状态。搜索不会遍历转置表，所以这一表示变化不改变访问顺序。

验收记录为 `certificates/defense-pairing-dfpn-compact-v1/acceptance-v1/acceptance.json`，SHA-256 为 `22c686e616bfbeec3dc733f53eccd531e76c956a3e1904660258463abab73588`。审计覆盖 288 个确定性小局面以及以下八种配置：`pairing_nodes` 为 0 或 32，`order_seed` 为 0、1、8 或 `2^64-1`。每个冻结二进制执行 2,304 个案例；紧凑静态版与 UBSan 版的输出逐字节一致，全部 2,304 份终态证明通过独立 Python 极小极大真值判定和证明重放。

真实宽 9 对照见 `certificates/defense-pairing-dfpn-compact-v1/width9-memory-control-v4-bytes/report.json`，SHA-256 为 `a710f8f35bd2edf96d8b21808119d6e88d3bd2512b7360e8eefb6e818947ab18`：

| 实现 | 峰值 RSS | 墙钟时间 | stdout SHA-256 |
| --- | ---: | ---: | --- |
| 旧冻结实现 | 174,472 KiB | 4.267 秒 | `edf6e03af7a0a4aab715c929ec8b48cf2260c8ee0160d4cadfb20a87aa797b42` |
| 紧凑字节实现 | 84,624 KiB | 3.941 秒 | `edf6e03af7a0a4aab715c929ec8b48cf2260c8ee0160d4cadfb20a87aa797b42` |

紧凑实现使用旧实现 48.50% 的峰值 RSS，同时产生完全相同的 226,853 字节输出。这是表示层和验收语料上的等价证据，并不单独证明所有可能输入上的程序等价。任何大规模运行若返回 `safe` 或 `unsafe`，仍须沿用现有独立残余证书检查器重放后才能进入结论。

冻结静态二进制位于 `certificates/defense-pairing-dfpn-compact-v1/build-v2b-bytes/pairing-dfpn-compact-bytes-static`，SHA-256 为 `2767ee091a7cfbe91aa7060ddd30d93a7390041c4493f6fb8de45db25ba6be82`。对应源码 SHA-256 为 `28a8cf1de27e9431df05f2997c36653df453f9b7e990e3c234133d147b38acc7`。

amax77 的待命部署包为 `certificates/defense-strip-diagonal-compact-v1/deployment-r2/connectplay-strip-diagonal-compact-v1-20260906-r2.tar.gz`，SHA-256 为 `d750f121b183d8434c545aea2738adea4bdb4c1d16a6920edf50642b5916845e`。它只允许在 `/home/amax/xzq` 下运行，使用 `nice 19`、单个经空闲采样确认的物理核、256 GiB 单进程地址上限和 256 GiB 可用内存门槛，并固定北京时间 22:59 软停、23:00 硬截止。该 r2 包只作已校验的待命快照；实际启动参数要根据同晚中预算宽 11–14 运行的终态重新冻结，避免重复同一条搜索轨迹。

2026-09-06 的第二阶段把 width 12–16 的六条 nodes32 轨迹延长到 3,540 秒；六条都以
`unknown_native_time_limit` 正常收口并通过本机冷审。它们证明紧凑后端在这些预算下可稳定运行，
但没有提供 G7 的攻击或防守证书。完整归档和逐项审计 SHA-256 见
[四行条带周期几何](DEFENSE_STRIP_PERIODIC_GEOMETRY_V1.md)。

该轮冷审发现 runner 的执行截止常量与 deployment 正确一致，而批摘要中的两个纯显示截止字段旧了
一小时。`tools/audit_strip_diagonal_compact_case.py` 现直接绑定冻结 runner SHA 与执行常量，并只把
这一精确的已知显示偏差作为显式审计字段接受；工具 SHA-256 为
`75e1a46fb34c581922f2af7f2906f14c507f03a22ff35d713d723a4a9e9777ba`。这一修正没有改变搜索结果，
也没有把任何 unknown 升格为结论。

## 最终时域 r25–r28 回收审计

amax77 上完成的 r25–r28 已通过只读 tar 流拉回四个全新目录：
`certificates/defense-strip-diagonal-compact-v1/remote-run-r25-complete-v1` 至
`remote-run-r28-complete-v1`。每个远端目录有 17 个文件；传输前远端清单、本地解包清单和传输后
远端清单的逐文件 SHA-256 完全一致。结果归档可逐文件还原本地运行树，原部署归档也与冻结
`source/` 树一致。

补强后的 `tools/audit_strip_diagonal_compact_final_horizon.py` SHA-256 为
`7c7b2ee0fdc688129be5f884ec12e3eb60abc8fa1d0520b8c669bb2feea06665`。它对每个部署逐项重算
143 个 source-manifest 文件，并把 config 的七个源码哈希、config/result 静态字段、解压后的 native
JSON 与 `result.native_statistics`、unknown 原因、result/lifecycle 哈希链以及冻结 runner 的操作截止
常量一起绑定。`pairing_nodes=32` 是每步配对搜索的配置预算；native 输出中的 `pairing_nodes` 是累计
搜索统计，两者语义不同。审计器只在配置预算为零时要求 native 的 pairing attempts/nodes/leaves
全部为零。

| revision | 个案 | 终态 | visited |
| --- | --- | --- | ---: |
| r25 | width 12, nodes 32, seed 0 | `unknown_state_limit` | 1,000,000,001 |
| r26 | width 12, nodes 32, seed 1 | `unknown_state_limit` | 1,000,000,001 |
| r27 | width 12, nodes 32, seed 8 | `unknown_state_limit` | 1,000,000,001 |
| r28 | width 13, nodes 32, seed 8 | `unknown_memory_limit` | 953,430,641 |

前三例的 native 原因为 `state_limit`，r28 为 `memory_limit`，且四例的 native 统计都与 result
逐字段相同。四个直接子进程均以零状态退出并被回收，没有 hard timeout、资源停止、软截止停止或
硬截止停止。冻结 runner 的操作 guard 为 2026-09-06 22:07/22:08 UTC；批摘要仍显示交接前的
14:59/15:00 UTC 标签，该 25,680 秒偏差只作为已识别的显示元数据记录。

四例集合为
`certificates/defense-strip-diagonal-compact-v1/final-audit-r25-r28-v2/collection.json`，SHA-256 为
`bcdaeac368a525a0b37580f38a18642d0ab903fa992a89166d2a5b285fbfe7ac`；验收记录为同目录的
`acceptance.json`，SHA-256 为
`5d18bb45895e2df5480ce8c674f72aa08d5ac4a447f165624f3ada2f40943c5e`。四例都没有终态证书，
`proof_checked=false`、`full_g7_defense=false`；结论仍为 **unknown / inconclusive**。
