`tools/local_game_wide_residual.cpp` 与 `src/connectplay/wide_residual.py` 的本次审计未发现充分条件、64 位处理或证书收集的正确性差异。两个 core 文件未作修改，运行前后 SHA-256 一致。完整源快照、已有 control、UBSan 构建、18 项测试输出及哈希清单位于 `certificates/defense-wide-residual-audit-v1/`。

设 F 为未被 Breaker 命中、在剩余空格上的极小目标族，Φ(F)=Σ(e∈F) 2^(-|e|)，w(v)=Σ(e∋v) 2^(-|e|)。在 Breaker 回合，选择 w(v) 最大的空格 v 会删去权重 w(v)。随后的 Maker 着 u 最多增加删边后仍含 u 的权重，至多为原 w(u)，又不超过 w(v)。因此下一个 Breaker 回合前的 Φ 不增。残余目标去重及删除包含别的目标的冗余目标只会进一步降低 Φ。若初始 Φ<1，就不可能出现权重为 1 的空目标，所以这是有效的防守充分条件。

在 Maker 回合，任意首着把势增加至多 max_v w(v)，所以 Φ+max_v w(v)<1 可先转入上述 Breaker 回合不变式。neutral 首着的增量为 0，也被同一个界覆盖。两种条件都必须严格小于 1；条件失败不表示不可守。测试包含 Maker 回合恰等于 1 且不可守的相交二元目标 `[3,5]`、Breaker 回合 Φ=1 且不可守的四环 `[3,6,12,9]`，以及恰等于 1 但有配对防守的三个不交目标 `[3,12,48]`。

棋盘必须为偶数格、Maker 先行。每次双方着子都恰消耗一个空格，因此剩余格为偶数时轮到 Maker，为奇数时轮到 Breaker。归一化只重标活跃顶点，没有减少剩余格数；状态键同时包含完整边集合和准确 empty_count。非活跃空格彼此等价，native 的 bit=0 和证书的 move=-1 都必须消耗一个 neutral 空格。Python checker 单独生成全部活跃着子和存在时的 neutral 着子；测试删除了六格 `[3,5]` 攻击证明中仅能经由 Breaker neutral 应答到达的 `[4,[1,2],...]` 行，核验器正确拒绝缺少该分支的证明。

C++ 使用 uint64_t 表示格位，unsigned __int128 表示 dyadic 整数权重。64 格满掩码走单独分支，没有执行 uint64_t 左移 64。稠密重标最多向位置 63 左移；countr_zero 仅用于非零掩码。最大 dyadic 指数为 64，阈值 `Weight{1}<<64` 在 128 位类型中可表示。权重总和有提早截止，输入最多 10000 个目标，累加不会溢出 128 位。原始十进制目标由 from_chars 拒绝负数、0、溢出、尾随字符与棋盘外高位。

搜索中只有完全相同边关联的顶点才作 twin 等价缩减；哈希冲突仍以包含 empty_count 的完整 State 相等关系区分。证书收集重新枚举对方的全部活跃顶点，包括 twins，并枚举 neutral 分支。Python checker 使用集合更新、独立归一化和精确 Python 整数势检验，没有调用 native oracle 或依赖其 twin 剪枝。多余选择行、潜势叶上无关的选择行、漏行和不可用着子都被拒绝。原始稀疏格号可以经由递增活跃格重标对应到同一抽象游戏；这是合法的局部策略重标，不能把这种等价性误称为目标篡改漏洞。

有限差分范围如下：

| 检查 | 已完成范围 |
| --- | --- |
| 四格全部非空目标族的任意子集 | 32768 个游戏，与旧原坐标精确 LocalGame 真值比较 |
| 两个 native 构建的完整证明 | 现有 control 与新 UBSan 构建，共 65536 份证明逐份独立核验；计数与 certificate_states 一致 |
| 随机六格、八格 | 固定随机种子，各 96 项，共 192 项；包含重复、冗余目标及 neutral 格 |
| 剩余回合奇偶 | 三格 residual 的全部 128 个目标族，所有通过势条件者都由合法 Breaker 先行的 LocalGame 中间局面确认 |
| 64 位边界 | bit63 单点、含 bit63 的叉、满 64 位目标、32 个不交配对、64 个 63 元目标及稀疏高位重标 |
| 篡改与协议 | side、size、format、targets、奇偶、重复行、非标准行、漏选、无关行、非法着子、越界输入、unknown 与错误一方 |

测试在本机 CPU 0、1 上运行，外层 119 秒时限及 1 秒强制结束宽限未触发。持久 native 批模式避免逐例启动进程；包含 UBSan 编译在内共 **11.30 秒，18 项全部通过**。四格完整双构建差分耗时约 6.24 秒，编译约 4.28 秒。使用全新 `--basetemp=certificates/defense-wide-residual-audit-v1/pytest-basetemp-run01`，没有清理或复用既有临时目录。

测试证明的是这些有限范围内的一致性与上述充分条件的数学有效性。未把新条带上的 unknown 当成排除，也未对尚未完成的宽条带搜索作安全或不安全结论。新的 format 是 `residual-hypergraph-potential64-v1`，需要此专用 checker；原先 residual 的协议和实现保持独立。
