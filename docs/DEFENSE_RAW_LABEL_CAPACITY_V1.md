16 项真正均匀 raw 容量标签搜索已完成并冷审，合计 1,600,000,000 次原生评估。
没有找到容量至少 97 的策略重排；16 项均有效结束，运行失败／未决项为 0。
这一结果是限定随机种子的启发式结果，不是所有 24! 双射的排除证明，也不是
容量 96 的通用上界。

| 原已证来源 | 当前 g1 两个实际 kind、各两次种子的最高 raw |
|---|---:|
| u0 容量 93 | 93 |
| u0 容量 95 | 95 |
| u0 容量 96 | 96 |
| u2 容量 90 | 72 |

最后一行是在 g1 horizontal-staggered 形状中的重嵌入结果，保留其原 vertical
形状的容量 90 结论。每项使用 1,152 个既有完整映射种子，加独立随机种子。
原生预算为 60 秒或一亿次评估，先到即止，独立进程墙限 75 秒。实际均先达到
一亿次评估，约 18 秒／项；没有在运行中扩大预算。

新 schema `connectplay-raw-label-capacity-question-v1` 直接声明每条不同真实
七线的整数权重为 1，阈值为 97。不存在伪造的 dual bound 或“已知最大值 96”。
同一真实线被多个目标保护只计一次；不同真实线即使折叠到同一周期线类仍各计
一次。权重全 1 使 native 的 weighted score 与 raw 完全相等，因此搜索本身
优化 raw，而非仅在其他权重搜索中旁观 raw_champion。

四份完整原 source pool／release／原终审报告首先按字节与完整 certificate
semantic 身份核对，再验证每个 proposed mapping 为完整 24 标签双射及逆映射。
全部 48 个输出 proposal 在服务器及新本机进程中重新通过实际 bbox／区间胜线
集合计数；6 项本机回归和服务器 6 个原生计分控制均通过，含原容量 96 正例。
若出现 97，会输出包含完整原 proof 子组件的普通候选池并明确等待 fresh
component checker 重放；本批没有此类候选。

证据为 `certificates/defense-raw-label-capacity-v1/deployment-v1/final-audit.json`，
SHA256 `c46b79c6c622a7c7b95f76df1548150d2d30f359a53c5dccc8665a4abc674fd4`。
矩阵 SHA256 `20562805387e98ce3721ac2071ea0b7e08f21034112f1fe7709cee84139e122b`；
raw 模型 SHA256 `7b8a69edc1f085e6fe13ccd51dfadf52874a509ed22dbf4d8e39341f2128c431`；
63 文件源清单 SHA256 `81e399580504123c4b87bdfceab4b396b08aaeeea00cf3e21a7443111f1255cb`；
源包 SHA256 `23bf4fecb7c958f2b669645b69d234e29f29474ad221ae2332ecf40879bc29b0`。

服务器目录为 `/home/amax/xzq/connectplay-raw-label-capacity-v1-20260906`。
2026-09-05 23:59:40 UTC 在实测空闲 CPU 40–43、nice 19、每进程 32 GiB 和
900 秒守护上限下启动，持续保留 RAM 64 GiB／disk 8 GiB 底线。76.529 秒后正常
exit 0，计算 session 228526，remaining_members=0；回收时再次确认无活跃所属
成员。141 个文件逐字节校验通过，全部原件保留。回收包
`terminal-evidence.tar.gz` SHA256
`3958b0dd3adf4ce95a009e1ef37234992f03814ab09b03e5c1ffc96c469a8a04`。

不再扩大原四源的同题均匀搜索；后续改用新近已证目标族，优先检查它们在既有
实际块中的容量与方向分布。
