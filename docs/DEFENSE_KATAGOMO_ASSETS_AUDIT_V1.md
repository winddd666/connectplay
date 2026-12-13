# KataGomo 七子条带权重与规则核查

2026-09-06。本次有界只读调查**未找到可直接下载的 ProveSevenInARow 权重或自对弈数据**。公开规则与当前 `upper` 条带目标相符，但现有资料不能直接给我们接入一个已训练模型。没有安装 KataGomo、下载大型发布包、运行训练或联系作者。

## 查到的公开内容

作者的 [MathOverflow 帖子](https://mathoverflow.net/questions/471302/can-gomokufive-in-a-row-draw-on-an-infinite-board-what-about-other-m-n-k-game) 报告训练宽度 9–31 的四行棋盘，并估计 Breaker 开始占优的宽度约为 30；作者明确区分这种估计与数学证明。[官方旧 README](https://github.com/hzyhhzy/KataGomo/blob/master/README_old.md) 将该实验记为完成，模型结构为 `b10c256nbt`，但没有给出对应下载链接。

通过 GitHub 官方 API 完整取得两个官方仓库的公开 release 列表（每页 100 项，响应均无下一页）：

| 仓库 | release 数 | 附件数 | 对应七子条带资产 |
| --- | ---: | ---: | --- |
| [KataGomo](https://github.com/hzyhhzy/KataGomo/releases) | 21 | 70 | 未找到 |
| [KataGomo_fork](https://github.com/hzyhhzy/KataGomo_fork/releases) | 18 | 29 | 未找到 |

已检查标题、说明、附件名称及下载链接。现有 Connect6、3D Connect7 等发布项对应其他规则，不能充当这里的模型。此处“未找到”限定于核查过的官方来源，不声称作者从未在其他地方上传过。

新旧仓库的 [ProveSevenInARow 分支](https://github.com/hzyhhzy/KataGomo/tree/ProveSevenInARow) 当前均指向 `e8b3ab960f649302db1798eda30f737dfba7a328`。完整 tree 共 368 项、329 个文件，`truncated=false`，没有权重、checkpoint、SGF/NPZ 数据或压缩包资产。下载目录中的 `data/models`、`data/selfplay` 是脚本运行后生成的路径。[分支 README](https://github.com/hzyhhzy/KataGomo/blob/e8b3ab960f649302db1798eda30f737dfba7a328/README.md) 中的通用模型下载链接属于上游围棋 KataGo，未指向此实验。

公开 [selfplay.cfg](https://github.com/hzyhhzy/KataGomo/blob/e8b3ab960f649302db1798eda30f737dfba7a328/scripts/selfplay.cfg) 仅列宽度 13–19、`maxVisits=100`；[run.sh](https://github.com/hzyhhzy/KataGomo/blob/e8b3ab960f649302db1798eda30f737dfba7a328/scripts/run.sh) 使用 `b10c256nbt-fson-rvgl-bnh`。因此推断：这份配置只是一个训练阶段或旧快照，单凭它不足以复现作者所述的完整 9–31 训练。

## 与当前 upper 条带的对应关系

从固定提交的 [gamelogic.cpp](https://github.com/hzyhhzy/KataGomo/blob/e8b3ab960f649302db1798eda30f737dfba7a328/cpp/game/gamelogic.cpp) 逐个提取获胜分支，并遍历所有可能的最后落点，得到各分支检查的完整格子集合；去重和去除冗余超集后，与当前 `strip_targets(n, "upper")` 比较。当前支持的全部 13 个宽度 `n=4..16` 完全一致，目标数依次为 `16,23,26,29,32,39,46,53,60,67,74,81,88`。完整目标与来源哈希已保存为 `upper-rule-equivalence.json`。

双方轮流落一子；只有黑方完成声明目标才直接获胜；满盘仍未完成目标时白方获胜。源码允许把 pass 传入协议，但立即判该行动者输，因此不会给获胜策略添加有效选择。这与当前有限 Maker–Breaker 游戏的无 pass 语义相容。左右顶部二格缺口的分配对应 `upper`；不能把此模型直接当作其他 corner 变体的模型。

这一核查是源码语义与目标集合的有限差分，不是对这些游戏重新求解。当前实现上限为 16；作者关于约 30 的经验结果也不是现有 64 格程序已经检验过的结论。

## 对下一步的影响

目前没有可接入资产，因此不安排安装、训练或模型评测。当前容量 89 合成和精确搜索压缩继续优先。

若以后取得确切对应的权重，可将其作为搜索落点排序的候选：先在已有已证局面上比较与当前排序相同预算下的访问状态数和耗时。策略/胜率输出不参与证明验收。当前 residual 搜索还会重新编号格子并丢弃部分物理位置；几何神经网络需要真实棋盘嵌入，接入前必须解决这个状态对应问题，不能直接把抽象残余 mask 当作原始棋盘喂给模型。

## 本地证据

全部小型 API 响应、固定版本源码、作者帖子与评论快照位于 `certificates/defense-katagomo-assets-audit-v1`。关键绑定：

| 文件 | SHA-256 |
| --- | --- |
| 新仓库全部 releases | `86478ae28ec05167cd90647c993f30ab3e744c6b3b86111fcc3113c6c1bc2d03` |
| 旧仓库全部 releases | `d7a50a0884a0c97b705bfc8f1233d6323c9d464f04d5b2925450edd5b7fdef60` |
| 固定分支完整 tree | `368d791abf861001258534479c83eb8d46166a31608e8069c2232ef512a7d41a` |
| upper 规则对应报告 | `e23031c520826aea514c26214a8e592a09a49ae873e57cea55d46b06f6c93e14` |

`asset-audit-summary.json` 给出检索闭合范围与逐文件哈希；本次没有修改任何外部仓库，也没有新增服务器任务。
