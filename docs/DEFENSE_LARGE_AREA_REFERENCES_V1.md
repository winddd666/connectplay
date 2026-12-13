历史大面积队列的剩余 22 个未启动配置现已全部完成搜索及独立核验，guardian 为 exit0、remaining0，总生命周期4729.57秒。它们是原 frontier 的48–69项：2个三十格配置和20个三十二格配置；均为 time_limit，不能当作最优性排除。三个已核验检查点45–47的接续也全部通过终审，2080.52秒、exit0、remaining0，覆盖分别从119/113/105提高至121/116/118，分母均240。全局176/192纪录未变。

原70项登记矩阵的证据索引已完整合并，且逐项核对保存报告与结果哈希绑定：`certificates/defense-large-area-v1/completion-70-evidence-index.json`，SHA256 `c42a3a8926644d44364b7a8a77c9a35e626ca6c6665c5a46fdde33b12bd88b4a`。20个28格配置最好138/224，30个30格配置最好137/240，20个32格配置最好139/256；未决记录数分别8/13/12。这是各次已有独立重放的证据聚合，本次聚合没有再次重放大证明，也不表示原78批没有遭遇资源停止。新终态101份元数据、513187字节已下载并逐项SHA核对，位于 `terminal-references-20260906/`。

以下保留部署和阶段记录。搜索规则采用残余博弈 oracle、`improve` 候选模式和独立证明检查；本批改变的是证明保存方式，并显式把初始化与纯搜索耗时分开。

新目录为 `/home/amax/xzq/connectplay-large-area-references-v1-20260906`，监督器 PID 4083240，受保护 runner 的 PID/session/pgrp 为 4083241，启动 ticks 132819281。实测空闲后绑定 CPU `[40,42,44,45,46,43]`，6 workers，nice 19，单进程 32 GiB 地址空间。每项纯搜索 600 秒，局部查询 45 秒、500 万状态；全部初始化、原生进程、保存和终审都受同一 guardian 保护。UTC 2026-09-05 20:49:06 开始停止，20:49:16 硬截止，即北京时间 04:49:16，早于总授权截止。

源码包位于 `certificates/defense-large-area-v1/reference-campaign-v1/source.tar.gz`，SHA256 `4bbdf4c5ca70c202e7f33ebbfede48866f259546e451de86a5b505d330f2cc20`，37 个清单文件逐项核验。原 frontier SHA256 为 `18c2f4cba1e65365dac465fe4106e4abcba1bcd38dbb3a15410d6e398dcd633a`，残余 oracle 为 `04e2a6a7b7b2f15587117676a72c6c4e53966f84fba347ea3cbebed5dfeabc69`。启动后首 6 项已创建配置，主日志与子任务 stderr 均为空；这不是本批完成的声明。

每项拥有独立的 `objects/`，完整局部游戏身份、证明角色和证书内容共同决定对象 SHA256。物理块类型 `kind` 留在引用位置；相同证明用于多个类型时可共享同一对象。事件、编号检查点 `snapshot-NNNNNN.json.gz` 和最终 `result.json.gz` 只保存证明引用。所有对象和所有编号检查点保留，文件只以新建模式写入。旧服务器的事件、结果与检查点不变，没有删除或清理。

最终结果在完整终审前先保存。然后释放瞬时搜索数据，从磁盘逐个核对对象哈希并重建普通 partial-defense 记录，再调用原有 `verify_partial` 完整检查。对象哈希只能说明数据完整，不能替代博弈证明。`verification.json` 的成功记录才表示最终重放完成；只有 reference result、超时或内存失败的条目仍保留其未完成状态。

新结果格式是 `connectplay-proof-reference-record-v1`。消费它时需指定同一案例的对象目录：

```python
from connectplay.proof_artifacts import ProofArtifacts
from connectplay.block_coverage import verify_partial

store = ProofArtifacts(case_directory / "objects", area)
record = store.read(case_directory / "result.json.gz")
verify_partial(record)
```

旧的直接 JSON 读取工具不能将外层引用记录直接当作普通 partial-defense。缺少对象目录、哈希不符、角色或面积错配会导致读取失败，不能继续发布覆盖结论。本版存储按案例去重，尚未跨案例共享全部证明。

新增 `proof_artifacts.py` 与两项运行入口通过 Ruff。3 项测试覆盖完整往返与标准证书终审、未决记录保留、重复完整证明共享、缺失/篡改对象、角色/面积/路径错配和截断记录；使用新建测试目录保留此前失败夹具。完整 CLI 的小棋盘存储正控通过，从磁盘重建后的覆盖为 2/8、终审成功；该控未调用局部 oracle，不用于宣称搜索性能改善。

历史 case 22 的单独补验也已成功：在新 `connectplay-large-replay-control-v1-20260906` 目录，原保存结果完整独立重放约 739.55 秒，峰值 RSS 14,888,696 KiB，确认覆盖 118/240，仍有 1 条未决局部候选。监督器总生命周期 775.37 秒，exit 0，登记会话无遗留。此前 12 GiB 地址空间导致的失败保留为历史运行失败。源文件 SHA256 `28b760b3c5d98cf885443f2ec6707262531a57e5b49b111675e72016a25d3ccd`，补验源码包 SHA256 `4faf4130046db67f390f61f9fa4f6465c4f00ea494eccc9c24db7be189427d07`。

另外 12 份保存结果/检查点（36–47）已下载并逐份校验原 SHA256，共同的 13 份恢复输入约 999 MB，校验清单位于 `recovery-audit-20260906/downloaded-records-manifest.json`。这些输入的下载完整性不等于已经完成证明重放。补验已在 `/home/amax/xzq/connectplay-large-saved-replay-v1-20260906` 启动：监督器4089505、受保护session4089506/start ticks132893500，CPU48–51、4 workers、每进程32GiB，单项重放上限1500秒；UTC19:31:28开始停止、19:31:38硬截止（北京03:31:38）。36份源码及12份输入哈希启动前已验证，源包SHA256为 `8e07f41771fbb7ad5e18d9de3a1b7a541ef7e0b50c8d06098ec91c1d7028721b`。

UTC18:11进度：旧36–39四项全部补验通过，覆盖依次为125、131、119、131/240；新48–53六项也已完整终审通过，均仍为搜索时间用尽。新格式每个已结束案例的独立证明对象约51–74MB，6–12份编号检查点均保留。小状态快照位于 `saved-replay-batch-v1/status-20260905T181111.json`。不能把新22项搜索与旧12项补验混合统计，45–47的检查点通过后才安排独立续搜。

旧12份补验现已全部成功，1431.507秒、exit0、remaining0。36–44是9份完整搜索结果，45–47是3份已保存检查点；检查点通过不代表其搜索已结束。22份终态小文件已接收并核对哈希，共185603字节，位于 `saved-replay-batch-v1/downloaded-final/`。各项覆盖依次125、131、119、131、106、108、131、115、120、119、113、105/240。

已核验的45–47已在新目录 `/home/amax/xzq/connectplay-large-area-resume3-v1-20260906` 接续，保留原文件和已通过报告。新监督器4138447，研究session/PID4138448、start ticks133076384，CPU48、49、51，3 workers、32GiB/进程、nice19；各项追加600秒纯搜索、局部45秒/5M状态。UTC20:01:57开始停止、20:02:07硬截止（北京04:02:07），包含初始化、输入重放、搜索、保存和终审。绑定清单 SHA256 `f02925c926d6ee4f8defb42b2be230f75f1b1160f6d2ba6744f9a9d1e1eae799`；每项同时固定原输入与已通过验证报告的SHA，受护runner在启动时再次核对。复用原reference源码包，旧启动配置保留但不使用，实际配置为新 `resume-launch-config.json`。
