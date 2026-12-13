# 对 58 条关键周期线的局部加权合成

两题都已得到完整核验的正证：kind 0 达到 weighted 18 / raw 33，kind 1 达到 weighted 26 / raw 57。完整运行正常结束，全部源代码、输入和最终证据已归档并核对。

已证 90 构件打破了旧 33 线权重的第一类块能力 5 上限。含新 89 / 89 / 90 的 283 策略库随后出现新的 58 线见证：两类实际块对此集合的最大声明能力为 17 / 25，因此该有限库的任意周期全局覆盖仍不超过 `192−58+17+25=176`。本批针对这个明确缺口，合成第一类块 weighted ≥ 18 或第二类块 weighted ≥ 26 的新安全策略。

这只是打破当前有限库见证的局部定价问题。新策略即使越过门槛，也不自动给出更高的全局覆盖，更不等于完整七子防守。

## 完整物理问题及证明域

新模块 `src/connectplay/weighted_capacity.py` 使用独立 schema `connectplay-physical-weighted-capacity-problem-v1`。它保留每个实际块的完整 198 条七连线交集目录、全部完整交集 mask、格点标签、父几何和文件 SHA，并显式保存周期 `[8,6]` 的 192 个二元权重。

周期索引严格采用 `4*((y%height)*width+x%width)+direction_index`，逐实际物理线从其起点和方向投影到该索引；每条实际线保留自己的权重和 multiplicity。这里的行优先周期索引与其他工具可能使用的物理目录索引、列优先周期索引分别绑定，不互换。

每个完整实际交集是一个可选目标。一个物理交集包含至少一个所选目标时，其实际线权重计入目标函数；同一交集 mask 出现多次时，先汇总所有实际线权重，再乘相应 Or 覆盖式。没有原始容量 ≥ 89 或其他原始容量下限。未加权的总数和四方向容量只作为结果附加报告，独立字段 `weighted_capacity_upper_bound` 只表示该加权问题的已证上界。

完备性来自逐条物理线：任何安全目标族都可替换为它保护的全部完整交集，游戏变弱仍安全，实际保护的线集合完全不变。非负权重因此保持同一容量。故只有完整交集变量和完整重放攻击约束的 UNSAT，可以排除此精确实际块的所有局部声明目标族达到当前加权门槛；不排除其他形状或跨块协同。

负约束只来自完整 24 格攻击证书的独立重放。探索求解器可以使用初值提示、跳过 unknown；独立证明求解器始终保留完整问题域，只加入已重放攻击。未知回答、无证明 verdict 和搜索排序都不能用于上界。resume / 最后核验分别校验问题 identity、原始物理几何、权重的独立坐标折叠、初值实际得分、完整证明及加权上界字段。

## 输入与精确控制

权重原件 `certificates/defense-capacity89-recombine-v1/three-policy-g0-control/geometry-000.json`，SHA `c987ebcb6bf7d44f7cf948013225c95c2c87bbba2063598189d04e1aec4439de`，对应 283 策略库。问题同时保存原件全文、规范 JSON identity 和原文件 SHA。其旧有限库结论不外推到新策略。

本批矩阵 `certificates/defense-weighted-capacity-v1/prepared-v2/matrix.json`，SHA `18511bbc22d3ef39cdcaf71b18d8021bb784b1f27f7e769ece594e9328205af3`。两种块完整物理权重和分别为 62 / 73，包含实际多重出现。kind 0 初值是旧策略 42（raw 88 / weighted 17），kind 1 是旧策略 12（raw 88 / weighted 25），两份完整小证明均有 3648 个状态。旧 33 线的 `prepared/` 保留为独立控制输入，未启动搜索。

四格控制枚举全部 64 个完整交集族，用独立 minimax 与逐格物理计数证明加权最优为 1。原始容量 4 的对角初值加权为 0，正控允许降到原始容量 2 而达到加权 1；负控只证明加权上界 1，没有把原始容量 4 误作达到加权门槛。unknown 跳过无法变成上界；更换权重的 resume、重哈希后的单线权重篡改、索引转置、删除负证明及注入未加权上界均被拒绝。

7 项测试通过。三个独立原生控制均实际调用 oracle 并在另一进程重放：正控 result SHA `e901218837697efded0a1a17181d4281a1b09e042c9f7d2a895d4e5342fed7e7`；负控 `3a6ee7005ba49c37c2aed361013f9e6b4fb03a3bcb54e15a1f90fdb1062b8e4a`；unknown 控制 `97ee93f61e205122d147f8a9b2299d181c0dbe689e56c7b13834cc1d2e39aa3c`，后者保存未决且没有攻击或上界。

第三位研究者用另一套 bbox 枚举独立核对两块所有实际线、权重和、全部输入字节/规范绑定、旧初值分数及模型证明域。报告 `certificates/defense-policy-capacity-v1/weighted58-independent-review.json`，SHA `ecd3119ebf8d77acd666de23e3e2ac83a7cbe61269110bfec52314de9f982ebf`。

## 冻结部署

amax77 新目录 `/home/amax/xzq/connectplay-weighted-capacity-v1-20260906`，2026-09-05 21:03:30 UTC 启动。监督器 PID 136774 / start ticks 133984693；研究 PID/SID/pgrp 136777 / start ticks 133984723，UID 1000，boot ID `e54ff058-bbb3-49d4-baa4-a5be866519f4`。

实测从候选 16–19 选择 CPU 16 / 17，两者空闲；全部成员 nice 19 / 32 GiB 地址空间上限，工作目录正确。RAM / 磁盘底线 64 / 8 GiB，整个守护 2400 秒、硬截止 21:43:30 UTC，并显式保证不超过北京 08:30。与容量 91 的 CPU 20 / 21 分离，总共四核。

160 文件 source manifest SHA `cb58b4154fa86700638b4505691cd8fe5fd52734a826318a7ea2e8930b745a74`；输入绑定 `fdc715abcbe51e34195c03e03c6af449ec529130318dcaaba7800dc55b70b12b`；加权模型 `0b879be468a15e865a0c9125b9c53b4ec4cecf2af737754ee5a1103755a5bbc5`。原容量模型、所有旧批和证书不变。

新守护先重复原生正负及 unknown 控制，再用 52.492 秒完整重放容量 90 的 197788 个防守状态和 700160 个攻击状态，绑定后导出 6615 份攻击。两题各自重新重放输入，并行搜索 1200 秒，最终独立核验各最多 600 秒；oracle 45 秒 / 5M 状态，进程上限 120 秒，缩减 100k 状态、最多 100000 轮。每份新完整攻击立即持久化，完整检查点每 30 秒或终态/新未决保存；结果先完整保存再启动最后核验。

运行结果位于 `weighted-output/kind-000/` 与 `weighted-output/kind-001/`。首次 verdict 不作为正式正证；只有完整结果和最后独立重放的绑定通过后才签出新能力。

## 两题正式正证与完成

两题均找到完整安全策略并独立核验，守护以 exit 0 / remaining_members 0 正常结束，累计 158.935 秒。kind 0 在第一轮、一次 oracle、171 个原生状态后达到 weighted 18；kind 1 在第四轮、34 次 oracle、5767 个原生状态后达到 weighted 26。无 unknown 或跳过。纯搜索分别 5.675 / 5.979 秒，最后独立重放 41.667 / 41.333 秒，重放输入攻击分别 700160 / 700558 个状态。

kind 0 的实际六目标是 `[20,2359296,4718592,4416,5248,165888]`；完整防守 220 个状态。raw 为 33，方向 `[0,17,0,16]`，weighted 18，方向 `[0,13,0,5]`。本机释放 `releases/kind-000-v1/release.json` SHA `1058301624a9f18ef7603f22d4b6449c2caa6fbb28ce0814472a3bbc2d1d733d`；标准完整小证书池 `policy.json.gz` 1255 字节，SHA `5d69f37eaff27fd103b67e451060e5ef2cdc363a59d1a4a68120ebb59b7c1490`。完整结果 SHA `945bcd014233c904ffbeb5b7824605cd77d7c45ccedb28cfef47492306efd0e6`，最终独立重放 SHA `bbf06b559458584176d4dfc033348307bc71663c68a43a3f598e89afc6d055a4`。

kind 1 的实际十一目标是 `[72,2176,81920,2621440,273,546,1092,8388626,8945664,15,15728640]`；完整防守 5896 个状态。raw 为 57，方向 `[8,11,12,26]`，weighted 26，方向 `[8,7,2,9]`。本机释放 `releases/kind-001-v1/release.json` SHA `e3c67764bfbd02f5cd5371107916f1e7cfb6524e861851ccb0a35f831aa7a299`；标准完整证书池 26732 字节，SHA `9229079e97656d358487a4f781df882fb256b182abd2ea0a5f0701a0569faeb3`。完整结果 SHA `07fa665d9391a9b47702a92bcd09d7031eba46abb6399f53e32e59383a22e77c`，最终独立重放 SHA `88db08d352f769ecca5f59021a56c747137dd60f0138786c1e35865cbb98f88c`。

这两份低 raw 容量构件能突破指定加权门槛，说明不能给定价子问题强加高 raw 下限。它们仍需加入有限库后重新求全局见证或实际重组，当前两次局部成功不能直接宣称全局覆盖提高。

终态归档 `certificates/defense-weighted-capacity-v1/deployment-amax77/terminal-evidence.tar.gz`，37542942 字节，SHA `0e57ae775da97f3d7c2d84e240a28efd46be4450d891c8f762ece3d54663b05a`。219 个冻结运行和终态文件在本机逐个 SHA 核对，包含完整初值、物理权重、源重放、全部最终正负证明及运行源代码；本机未重复无预算的大游戏证明。两份释放的小证明另在 `releases/` 按 SHA 签出。

## 后续新权重的通用入口

`tools/prepare_weighted_round.py` 接受新的 bound 原件与 SHA、若干已证完整初值池与 SHA、源完整结果释放绑定和已验证控制矩阵。它从新文件的每个实际 kind 最大能力生成新门槛 `maximum+1`，重新建立完整坐标目录和权重，选择所给池内加权能力最高的实际证书；不会复用旧58线的问题 identity 或门槛。当前继承已审核的二元权重 schema，非0/1有理权重明确拒绝，后续若需要须另外引入显式缩放和对应验证。

新控制器 `tools/run_weighted_round.py` 可按源 schema 分别完整重放原始容量或加权容量结果，只有完整重放通过才导出攻击池；新问题的初值和最终结果仍各自完整核验。旧58线仅作为有界通用准备/三原生控制的回归输入，没有重新启动正式oracle。通用控制矩阵 SHA `25bbc41b087ec54b05fa16aa6dbab240d88fe34addb5a0c29d63a576212645ca`，三个真实原生正/负/unknown 控制均通过独立重放；汇总 SHA `81f58f70511f4715ee4d400b2d35265cd93334649d0dc5ab9ab256fbd376e741`。
