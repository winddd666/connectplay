# 四行条带的周期角归属，版本 1

## 结论

固定 `width × 4` 矩形分块以后，论文构造中仍可自由选择的最大分段只有斜线跨过竖直块边界时的
`2+2` 分割。现有 `upper/lower/left/right` 只覆盖了六种二角局部族中的四种；此前漏掉的第三个
矩形对称类是

```text
A = {upper_left, lower_right}
B = {upper_right, lower_left}.
```

把 A、B 沿水平方向交替铺设时，每条正斜率临界线和每条负斜率临界线都恰由一个相邻块负责。
A 与 B 又在水平反射下同构。因此 A 曾是一个可直接导出无限棋盘防守的新候选；本轮精确搜索现已
证明 width 10 的 A 局部游戏为 Maker 胜，四条不同轨迹的攻击证明均通过独立冷回放。

对于 width 10，这个候选还有一个严格的唯一性结论：在“固定 `10×4` 分块、每条跨界 `2+2`
斜线选择一个最大二元分段、各块独立应答”范围内，任何尚可能成功的周期归属都必须等价于 A/B
严格交替。证明见下文。若 A 得到安全证明，便完成这条无限棋盘路线；若 A 得到攻击证明，这个范围
内的 width 10 周期归属全部封闭。后一种情况现已发生，因此这个固定 `10×4` 模型没有周期解。

## 论文归约与坐标

[Cazenave 等，*Towards solving the 7-in-a-row game*（CoG 2021）](https://ieee-cog.org/2021/assets/papers/paper_125.pdf)
的 Theorem III.1 说明：把顶点分块，并保证每条原胜线包含某块中的一个局部目标后，各块的 Breaker
策略可以独立组合。Theorem III.3 对 `4×n` 块给出水平、竖直、斜向和角部截短目标；图 1 明确把
`3+1` 分割交给三元侧，把 `2+2` 分割交给其中一侧。仓库中的坐标实现
`src/connectplay/strip_defense.py` 与这一定义一致，并绕开论文公式 (8) 的排版下标问题。

设一个块内坐标为 `0 <= x < width, 0 <= y < 4`，四个二元角目标为：

| 标签 | 坐标 | 斜率与边界角色 |
| --- | --- | --- |
| `upper_left` | `(1,0),(0,1)` | 负斜率，左边界右端点 |
| `upper_right` | `(w-2,0),(w-1,1)` | 正斜率，右边界左端点 |
| `lower_left` | `(0,2),(1,3)` | 正斜率，左边界右端点 |
| `lower_right` | `(w-1,2),(w-2,3)` | 负斜率，右边界左端点 |

在水平相邻的块 `i,i+1` 之间，覆盖条件准确地化为

```text
正斜率：upper_right ∈ S_i  或  lower_left ∈ S_(i+1)
负斜率：lower_right ∈ S_i  或  upper_left ∈ S_(i+1).
```

竖直方向的块类型变化没有增加自由度：每个临界四点斜段的两个二元部分处在同一条四行块带内，
所以上述条件在每一条块带中分别成立。周期只需沿水平方向研究。

## 对称类

当 `width > 4` 时，保持矩形分块的点群由水平反射、竖直反射和 180 度旋转组成。16 个局部角子集
在此群下有 7 类，二角子集恰有 3 类：

| 二角类 | 代表 | 旧名称或状态 |
| --- | --- | --- |
| 水平相邻 | `{upper_left,upper_right}` | `upper`；`lower` 与它反射同构 |
| 竖直相邻 | `{upper_left,lower_left}` | `left`；`right` 与它反射同构 |
| 对角 | `{upper_left,lower_right}` | 新 A；另一条对角是反射后的 B |

这解释了 width 15/16 上 `upper/lower` 的搜索行为相同而 `left/right` 很快被证伪：四个参数只有两个
旧的本质类，并没有覆盖对角类。

## 任意周期的结构约束

寻找 Breaker 构造时，可以不失一般性地让每条边界、每种斜率只选择一个端点。若两端都选，去掉
其中一个仍保持几何覆盖，并只减少 Maker 的局部获胜目标。

长度为 `p` 的周期有 `2p` 条“边界 × 斜率”约束。每条恰选一个端点，因此所有块收到的角目标数
之和恰为 `2p`，平均每块两个。

局部 Maker 胜对增加目标单调：若一个角子集已被证伪，包含它的任何更大角子集也被证伪。任意三个
角至少包含一个竖直相邻对，即 `left` 或 `right`。一旦该宽度的竖直类被证伪，周期中若有块收到
零个或一个角，平均数迫使另一个块收到至少三个角，后者已被证伪。因此所有可能成功的块都恰收两个
角，只需考虑上表三类。

对 width 10，三类中的水平相邻族和竖直相邻族都已有完整攻击证明，故只剩 A、B。A 后接 A 会漏掉
正斜率边界，B 后接 B 会漏掉负斜率边界；A 后接 B 和 B 后接 A 均完整覆盖，所以唯一剩余序列是
严格交替。

同一论证对 width 15/16 已排除含三个以上角的块，但水平相邻类目前仍未知。因此这些宽度仍可有
使用 `upper/lower` 与 A/B 的混合周期；证明 A 安全仍然立即足够，证明 A 不安全则把剩余空间压回
纯 `upper/lower`。

## 枚举与独立物理检查

`src/connectplay/strip_periodic.py` 实现：

- 四个角目标的显式坐标；
- 从每条边界的左右端点选择构造周期；
- 两条符号覆盖条件；
- 对超级单元中全部 `16 × p × width` 条七连线代表作物理坐标检查；
- 局部子集及周期在矩形反射、周期平移下的规范化。

`tools/enumerate_strip_corner_periods.py` 枚举 exact-one 归属并计算初始精确 dyadic 势函数。width 10、
周期 1 至 6 的几何对称类数依次为 `2, 5, 9, 26, 62, 205`；全部通过物理覆盖复查。排除含已知
竖直失败子族的块后，各周期剩余类数为 `1, 2, 2, 4, 4, 8`；再去掉对角类后，每个周期只剩一个
类，即重复写出的 uniform `upper/lower` 类。这个有限枚举是对一般计数论证的实现级交叉检查。

当前源码对应的枚举报告为
`certificates/defense-strip-geometry-v1/periods-width10-p6-v2.json`，SHA-256
`7fb1847cd47a0cc19e754cf0232a7a7c3c20ab98298c3aedd0ac19da6be2e4d7`。下载的论文 PDF SHA-256 为
`52ed18db5a46e196d949c161e8219bcc1c0835803b41447a7012920a93815efd`。

所有三个二角类在 width 10 的根势函数分数完全相同：目标权重总和 `392/128`，Maker 首手的最大
关联权重为 `64/128`，根界为 `456/128`，不能由势函数叶直接判定。低预算 DFPN 也没有秒杀新类：
width 9 和 10 的 A 类在 nodes32、1,000,000 状态预算下都以 1,000,001 次预算检查返回 unknown。
诊断报告 SHA-256 为 `902f649839ddc2b52290ee196aed82eefa7b88c63b1128ff55ba737dc9041f29`；unknown
不提供排除结论。

## 可冻结求解链路

`tools/solve_strip_diagonal_periodic.py` 专门求 A 局部族。每次运行在启动 native 前完成两项检查：

1. 枚举 A/B 两块超级单元中的全部物理七连线代表并确认完整覆盖；
2. 逐掩码水平反射 A 的目标族，确认恰好得到 B 的目标族。

因此 A 的 safe 证明经原 Python residual checker 回放后，可以同时传送为 B 的 safe 策略，并把
`full_g7_defense` 标为真。unsafe 证明只排除这个对角类，unknown 保持未决。wrapper 还核对 native
算法名和 `order_seed`，保存压缩原始输出，并绑定所有源码与二进制哈希。

portfolio v2 静态程序的小宽度回归均得到完整攻击证明并通过独立回放：

| 宽度 | nodes / seed | 搜索状态 | 回放状态 |
| ---: | ---: | ---: | ---: |
| 7 | 0 / 0 | 14,536 | 974 |
| 8 | 32 / 8 | 28,229 | 1,521 |
| 9 | 32 / 8 | 908,772 | 2,735 |

11 项几何测试覆盖 width 7–16、旧四族精确复现、七个局部对称类、A/B 反射同构、周期物理覆盖和
一般计数边界，全部通过。总验收文件
`certificates/defense-strip-geometry-v1/diagonal-wrapper-acceptance-v1.json` SHA-256 为
`e5aa8a0d338fc7489e28ce3162bd2e04bad7204b3c7782b4fecb1cffe980d14c`。

width 10 的冻结运行参数应以 portfolio v2 静态程序为准：`max_states=1,000,000,000`、
`seconds=7,200`，至少交叉 `pairing_nodes ∈ {0,32}` 与 `order_seed ∈ {0,8}`。单例命令为：

```bash
PYTHONPATH=source/src:source/vendor nice -n 19 python -u \
  source/tools/solve_strip_diagonal_periodic.py OUTPUT \
  --width 10 \
  --native source/bin/pairing-dfpn-portfolio-static \
  --native-source source/tools/local_game_pairing_dfpn_v2.cpp \
  --max-states 1000000000 --seconds 7200 \
  --pairing-nodes 32 --order-seed 8
```

冻结包沿用既有 portfolio 部署中的 `vendor/z3`。Python 回放的导入链还需要 acceptance 文件
`sources` 字段列出的 `strip_defense.py`、`strip_periodic.py`、`pairing_residual.py`、
`wide_residual.py`、`block_native.py`、`block_search.py` 和 `game.py`。

amax77 正式包为
`certificates/defense-strip-diagonal-budget-v1/deployment-v2/source.tar.gz`，SHA-256
`07359390119383f98db0c704b016d21247817bc4663242689e890261c032a77d`，大小 22,225,486 字节。
独立第二次冻结得到逐字节相同压缩包。source manifest、matrix、deployment 和部署验收的 SHA-256
依次为 `5fb8827e52e1a6be2950c87ad9d10d0b76b1b86506bacc56633a2cb4c7e3fd2d`、
`7dea3831132ea73b15b12c12534b2e63b4d3c3bc308a8e777717415d1b9b8c8d`、
`30bfe4125627df52c21c714e490a4941bd53ba1c0829b7bb8e07a8ccc9af6fb6`、
`5febd82bc6353c4ee7554bfb8fa57cb0ab915ebc0c2ce178287a6af4fe89aa7a`。

runner 只接受 SSH 别名 `amax77` 所指机器的实际 kernel hostname `amax`、既定 boot id 和 uid 1000，
且源目录和新输出目录都必须在 `/home/amax/xzq` 下。它排除已有作业使用的 CPU 集合，实测忙碌比例
不超过 20% 后才选四个单核 lane；每个 lane nice 19、地址空间上限 64 GiB。内存和磁盘底线分别为
256 GiB 与 100 GiB，软停止和硬截止为 `2026-09-06T11:59:00Z` 与 `12:00:00Z`。早先的
deployment-v1 错把 SSH 别名当作 kernel hostname，会拒绝目标机；该包只保留作审计，不能部署。

## 已有结果的含义

- width 10 `upper` 在 nodes0 轨迹上以 66,719,006 个状态得到 unsafe，并经独立回放；审计文件
  `certificates/defense-strip-alternate-budget-v1/remote-run-r1/independent-audit-v1/audit.json`
  SHA-256 为 `332274e1826581e33043093fd29ab93a8a22fadbc02a8c3f630d59891285b3b3`。
- width 10 `left` 本轮以 414 个搜索状态得到 unsafe，216 个证明状态由 Python 独立回放；
  `certificates/defense-strip-geometry-v1/width10-left-proof-v1/result.json` SHA-256 为
  `ea34963491929b1588f9b7ecea3c87f24a913bf98e66ef146c6f04b3e96d99c1`。反射同时覆盖 `right`；
  `upper` 的反射覆盖 `lower`。
- width 15 的 `left/right` 均以 655 个状态得到 unsafe；width 16 均为 703。四份证明均通过独立
  回放。相同批次的 `upper/lower` 在约 1.33 亿至 1.47 亿状态处达到内存上限，仍为 unknown。
  批次审计 SHA-256 为 `7dfed151c6750d9b46782fad233e92f0bada87bb3770c5c1887d6cb73e190ed8`。

## width 10 对角类的精确封闭

amax77 冻结批次交叉运行 `pairing_nodes={0,32}` 与 `order_seed={0,8}`。四条轨迹全部得到
`unsafe`，搜索访问量依次为 195,066,355、144,541,583、74,298,495 和 77,180,855；对应
Python 独立回放状态数为 40,346、27,829、21,468 和 23,179。批次的四个直接子进程均正常退出并
回收，没有资源、软截止或硬截止中止，冻结 source manifest 保持不变。

远端运行归档 SHA-256 为
`079a62051da06d9106455f7c88093e9718e9d782719fefb6a95073e691d1ff74`。本机冷审重新构造 A/B
反射关系、周期物理覆盖和局部目标族，并从原生压缩输出逐条重放四份攻击证明；审计文件
`certificates/defense-strip-diagonal-budget-v1/remote-run-v2/independent-audit-v1/audit.json`
SHA-256 为 `25b5ffe46726554f30b2adc9d5bb40f077e4700ac2277a6780dec0aa8ed2ff3c`。

结合本页已审计的 `upper/lower/left/right` 攻击证明与周期唯一性论证，width 10 的固定四行矩形
分块、最大交段目标、块内独立应答模型现在全部排除。下一批应测试 width 15/16 的 A 类，因为这些
宽度的水平相邻类仍未决，而任何一个 A 类安全证明仍可直接给出无限棋盘构造。

本结论的范围是论文的固定矩形分块、最大交段目标和块内独立策略。它没有排除选择更短且可复用的
跨界子目标、改变顶点分块，或允许跨块耦合应答的构造。

## width 11 对角类后续结果

2026-09-06 的 amax77 中预算批次把旧冻结 portfolio v2 程序用于 width 11–14 的 A 类，参数为
`pairing_nodes=32`、`order_seed=8`、`max_states=1,000,000,000`、单例 2,640 秒。width 11 在时间
上限前自行得到 `unsafe`：访问 330,037,836 个状态，原生计算 1,467.10 秒，生成 30,849 状态的
`residual-hypergraph-pairing64-v1` 攻击证书。直接子进程 exit 0 并已回收，没有资源停止、软截止、
硬截止或额外超时。

结果文件 SHA-256 为 `58ca483cf7cc61937f3940ab9548cdddbbebac7b6597b85681bbd25e2c5a6d21`，
压缩原生输出 SHA-256 为 `cab00d004114ea792a1224082e4af3a0185981e7a7ac593d624c449760f079bf`。
本机冷审重新构造目标族、A/B 水平反射和周期覆盖，再用普通 Python 集合递归重放全部 30,849 个
可达证书状态；审计记录
`certificates/defense-strip-diagonal-mid-budget-v1/independent-width11-r9-v1/audit.json` 的
SHA-256 为 `22ca6ccb362f3e0ea6bc286396f18410d08f700e4cbc58e56118ce02a4879e7c`。

整个 r9 运行目录的确定性归档 SHA-256 为
`83f9dd63185fe7f88a340d010196fe0746b421c0b0afa0d4d481745f05a4fdb8`。统一冷审同时核对四个
生命周期、冻结源码清单与宽 9 正控，并重放所有已决证书；审计 SHA-256 为
`c7db2da7a0632149eecb7d761a5bc0e6d1417d489c973bb7282aac58c19dd70a`。width 12–14 都在
2,640 秒预算后返回 `unknown_native_time_limit`，没有攻击或防守证书，继续保持未决。

因此 width 11 的 alternating diagonal A/B、固定块内独立应答候选也被排除。这个结果尚未排除
width 11 的其他角归属类，更不排除跨块耦合策略。

## 紧凑后端的 width 12 首轮

字节紧凑转置表通过完整差分验收后，width 12、`pairing_nodes=32`、`order_seed=0` 的单核轨迹运行
3,000 秒，wrapper 以 `unknown_native_time_limit` 正常收口；这项结果没有证书，不能排除或确认该
候选。远端运行归档 SHA-256 为
`d41b48cf2088b3f3932b8f36311d526a8a49c461b876514ec3f2eade4477d056`。本机冷审重新核对几何、
冻结源码、width 9 攻击正控和全部生命周期，审计记录
`certificates/defense-strip-diagonal-compact-v1/remote-run-r5-complete/independent-audit-v1` 的 SHA-256
为 `40b64b3b37fb742f8c87f435bfbcf3be63d8457e522dbdaed828d12892cbe459`。

同一后端的首阶段其余六条轨迹也都以正常生命周期返回
`unknown_native_time_limit`：

| 宽度 | seed | 秒数 | 冷审 SHA-256 |
| ---: | ---: | ---: | --- |
| 13 | 0 | 3,000 | `91b76025c0dda642bcbc8f3b395c32a341bae127d0b1721d23e64d80ad8c63da` |
| 14 | 0 | 3,000 | `d811410137d032fdb3310b243cde1c5a7ae2fbf5f58ac2bdbe67c28fccecfe7f` |
| 15 | 0 | 3,000 | `2343f7c3cc18c0c3212793f9f8e7c47dcafb0175d8bb281a5fcd4796e38e033c` |
| 16 | 0 | 2,400 | `9729b4628ac106dc885af5b00d4684657409ae7b1fd75a9aa5bb446bc217750b` |
| 12 | 1 | 2,100 | `a3f7667538e7e875627ccd6d349247ace274630fe95bccee04c76e8ab1ba2448` |
| 12 | 8 | 1,150 | `83c4bbf5f46324ae7abb52352ee1f3a3a1818237af2134acc8c09904970ab4c5` |

这些 unknown 都没有被当作负结论。第二阶段在独立物理核上把 seed 1 的 width 12–16 和 seed 8
的 width 12 各延长到 3,540 秒；计划记录 SHA-256 为
`864e955f74588f9db1a5e9ec43ef1c474757fe8eb046b50baf4ba411cf9b77de`，其运行结果须在收口后另行
冷审。

## 紧凑后端第二阶段结果

第二阶段六条 3,540 秒轨迹都正常退出并回收，没有资源、软截止或硬截止中止；六条均返回
`unknown_native_time_limit`，没有防守或攻击证书，因而不增加正结论或负结论。本机冷审重新构造
几何与 width 9 正控，并绑定冻结源码、运行生命周期和结果归档：

| 宽度 | seed | 归档 SHA-256 | 冷审 SHA-256 |
| ---: | ---: | --- | --- |
| 12 | 1 | `b590d6a947e528fe54e0635ed221bea8218c789ddbd4d1a69080b330cbaf6a7c` | `3e29440bf40cfa7a99f4c1bd845223b8e17247d2afe03fe375a4e3c65eabe6ab` |
| 13 | 1 | `3b59583074b151c72b661713c75e6dedc24134c5868490c029cebc72f128914b` | `e5c30ac0c08c1ba5b7328651c3bf9af9dcf7f7d95d658cd3e4503ca60bc26609` |
| 14 | 1 | `915eb10b66316c5f13bf70ee047a8b924f987da03e90669e70a28c406a06baec` | `87d13174278c67f42127e605e1c7287fbd87ea951118b0e1eac146aab3e125ed` |
| 15 | 1 | `6badb16ffff9aaf6559ad5decf363c8f786a7d3a98a225a7ba077b73c85b2a65` | `a3949218fedae338adc240615592fac609fc4b1655a0644fca201d400dcdec82` |
| 16 | 1 | `555bad64b93f8972c7d1c5f6dfaa2d970b2eae98fba6e43a23dc724f9a21dd04` | `e214559918e9d1e7eb62d302d2d638498cf935fde165a00b915db7de10fc3358` |
| 12 | 8 | `1632af43ab2edbf64c3f0830e79742c7b6ee8bc58375bf25b5016ce0410bc1c4` | `35748cec6803c1309255a681eda03597ea3c8853923019a922454d1ca5d72fe8` |

六项汇总记录
`certificates/defense-strip-diagonal-compact-v1/second-phase-r13-r18-completion-v1.json` 的 SHA-256 为
`1fd503a4c42d12d745d9829e94bae2520ddbcdcc474620f13b25ec56fdf260bc`。

审计还披露并约束了一项元数据偏差：这六个冻结 runner 的实际软停、硬停常量正确绑定
`15:59Z/16:00Z`，但批摘要的两个显示字符串误留为 `14:59Z/15:00Z`。审计器直接核对 runner SHA
和可执行的 epoch 常量，只接受这一项恰好一小时的已知显示偏差，并在每份审计中保留原值；原归档
和 deployment 均未改写。修订后审计器 SHA-256 为
`75e1a46fb34c581922f2af7f2906f14c507f03a22ff35d713d723a4a9e9777ba`，既有 r12 回归审计 SHA-256
为 `98f578956c144514d5bfdf19c56ee8a90122e91bf3417e0d0a6fcffb9f833d6d`。

六条完成后，最终时域守护器按计划尝试 r25–r30；它们只在各自前驱完整收口、目标物理核及 SMT
同胞都低于 20% 忙碌率且满足分层内存门槛后启动。计划 SHA-256 为
`355e4729db0960557c3d07abdc8b601bacf65a0a3f2e54792fc6432f9bac2f9e`。这些长跑的进行状态不是
结果，只有终态归档完成并经过独立冷审后才能更新本模型的结论。

`2026-09-06T16:05:27Z` 的启动观察确认六条都已实际运行在计划核
`15/4/3/2/0/20`，runner 与 native 均为 `nice 19` 且单核亲和；守护进程 PPID 均为 1。每个成功
事件的可用内存高于对应门槛，目标核及 SMT 同胞的采样忙碌率均不超过 20%。r27 与 r30 各有一次
冻结 runner 二次预检拒绝，随后只在新空闲窗口启动，拒绝日志也保留。启动快照审计记录 SHA-256
为 `b5a604ae245835363e674bad535055f8988a6a36a53f2953ae0a138a8ea52b81`。这只验证交接与资源守卫，
不预判长跑终态。
