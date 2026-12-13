# DFPN 同分支顺序组合，版本 2

这一轮没有改变有限超图博弈、证明数递推、势函数叶、配对叶或证明格式。新源码
`tools/local_game_pairing_dfpn_v2.cpp` 只在原静态分数相同的合法落子之间加入可复现的
顺序参数 `CONNECTPLAY_ORDER_SEED`。seed 0 保持版本 1 的低位优先顺序；非零 seed 用
SplitMix64 对稠密顶点编号生成确定次序。每个安全或不安全结论仍须由原
`residual-hypergraph-pairing64-v1` Python 检查器完整回放。

采用这种改动的原因是当前结果对搜索轨迹很敏感。配对预算 0 的 width 10 upper 在
5,000 万状态时未知，当前另一条 10 亿预算轨迹在 66,719,006 状态得到不安全证明并已
通过 Python 回放。反过来，本轮试过的严格 Maker 两步叉点叶虽然数学成立，却把
nodes32 的 width 7/8/9 访问量从约 1.6 万/67.6 万/100.0 万增到 3.8 万/71.9 万/
207.0 万。因此没有保留这个叶；直接产生更多零证明数会改变 DFPN 轨迹，不能从局部
逻辑更强推断搜索更快。

## 本地顺序筛选

在不收集证书的同一 1,000 万状态对照中，先筛 seed 0–15。seed 8 是同时改善
width 8 和 width 9、且在 nodes0 与 nodes32 都改善的最好候选：

| 配对节点 | 宽度 | seed 0 | seed 8 | 访问量变化 |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 8 | 525,549 | 486,969 | -7.3% |
| 0 | 9 | 5,551,882 | 3,517,555 | -36.6% |
| 32 | 8 | 675,560 | 537,690 | -20.4% |
| 32 | 9 | 999,940 | 888,934 | -11.1% |

完整 36 行筛选记录为 `certificates/defense-pairing-dfpn-portfolio-v2/seed-screen.json`，
SHA-256 为 `c9c333bd625c0757a9d801596fbceef267a4b465799c1616b1bcf02ea3e48053`。
seed 8 是小样本选择，不能保证在 width 15/16 单题上更快；它提供一条与当前运行不同、
但结论验证完全相同的确定搜索轨迹。

## 完整证明对照

使用静态程序重新求解并收集证书后，四个 upper 对照均为不安全，且每份证明均由
Python 从原标号目标族独立回放：

| 宽度 | 配对节点 | 搜索与证书收集访问量 | 回放状态 |
| ---: | ---: | ---: | ---: |
| 8 | 0 | 488,504 | 1,868 |
| 8 | 32 | 539,073 | 1,694 |
| 9 | 0 | 3,522,011 | 5,253 |
| 9 | 32 | 891,283 | 2,769 |

证书收集会继续求解回放需要的分支，所以这里的访问量与上一表只搜索时略有差异。
四份 `result.json` 的 SHA-256 依次为
`1e10a2a80c5e7a6afc8bb3221003ec63c9a746780ddb22daecdf65702d177b78`、
`1551179d04aedd13711db7a5285ea6efb17d93e06a4f28104bbd172de119c1c3`、
`6e506b5607bf5bd968fad1a2a877b2124fb925c8b4de417dd18313aa5f7c8cbd`、
`82f07f4e74d90f16f11a728b305c88e3e77f8083e039dca1d99d7ba2739f0c03`。

## 验收

seed 0 在 192 个随机六/八格目标族上逐字段复现冻结版本 1 的搜索统计和证明，只有新
算法名与显式 seed 字段不同。静态与 UBSan 构建又在三个非零 seed 上核对 256 个随机
六/八格游戏；全部结果与标号 `LocalGame` 一致，完整证明均由独立 Python 检查器回放。
状态预算不足仍只返回 unknown，非法 seed 被拒绝。pytest 共 9 项通过。

额外穷举全部 32,768 个四格目标族：320 个安全、32,448 个不安全，全部与标号精确
求解一致，69,664 个证明状态全部回放。审计 SHA-256 为
`23328bb11ec5a1ae29eaa9f7f4d0f775cc819537cb706ba5ca7ba71031633e0c`。

旧版源码保持 SHA-256
`4cc4390615d19dee9419127c830b97718a6928212704d05074f5c62b3d3bab5c`。新版源码 SHA-256
为 `23ef71cbf8502ee3dd8bf01318a1887419e981b129e56a9bad3c9ce89a18bd5b`。用 GCC 16.2.1、
`-march=x86-64 -mtune=generic` 构建的静态程序经两次独立构建字节一致，SHA-256 为
`b6fe59509c2bb1412d2bbb17fa1a72c5e786ca62eb2ab98928284855cd7888db`，ELF 标记最低
Linux ABI 4.4.0，`ldd` 确认为非动态程序。总验收文件
`certificates/defense-pairing-dfpn-portfolio-v2/acceptance.json` 的 SHA-256 为
`9e26d56fc1214ae20ea33e40615fcd79ad3e122eb7021b5ab1a2665aa7e7a557`。

## width 15/16 的 seed 8 正式批次

amax77 上的四条冻结轨迹已经完成：width 15/16 分别交叉 pairing nodes 0/32，统一使用 seed 8、
10 亿状态上限和 64 GiB 子进程地址空间上限。四题都在约 1.33 亿至 1.47 亿状态达到内存上限，
状态均为 `unknown_memory_limit`；没有安全或攻击证明，因而不改变数学结论。四个直接子进程均正常
退出并回收，没有资源或硬超时中止，冻结源码未变。

远端确定性归档 SHA-256 为
`def1a4e8c58e53451020b62ef016ae2190a4d4898e28d9a9e25112a244e4c36a`。本机冷审重新绑定目标族、
几何覆盖、原生输出、生命周期和 source manifest，确认四个 unknown 均未携带证明声明；审计文件
`certificates/defense-strip-portfolio-budget-v2/remote-run-r1/independent-audit-v1` SHA-256 为
`469a71307e9f54c9f0548fe07a48944a11e064a5381ac874bd2ccca2b090f1fd`。

seed 8 没有突破 width 15/16 的内存边界。后续条带搜索应优先改变局部角归属或状态表示，而不是继续
只更换同分支次序。
