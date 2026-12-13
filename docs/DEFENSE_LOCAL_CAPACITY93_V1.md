# 容量 93 的独立冻结搜索

已找到并完整独立核验同一实际 24 格块的容量 93 防守，方向计数 `[25,20,30,18]`。安全初值为独立重放通过的 92，完整交集变量不固定为旧能力；负证据来自完整 92 结果，经新守护再次重放后导入。新策略相对 92 新增 11 条、失去 10 条实际七连线，净增 1；它是能力交换，不是旧覆盖的严格包含。

问题文件 `certificates/defense-local-capacity93-v1/prepared/problem.json`，SHA `8c32e8b25b120b1b6482cc24ffcb909c853bffa859989594e43300b2f28854ad`，问题 identity `4c389ab17f3803ec4bd81cd3997040afefac5b22249548a8ce80e23b5d257fff`。输入绑定 SHA `1e4a35ee44639b5f2a92b91f5b7e2d933a14da9d60fab9c27231e48cb22ed002`；准备 overlay 为 81225 字节，SHA `aa6a4482337271de2cfb42c05164daae86bbc41f93888515aab2fc60f7f9d7d8`。

新目录 `/home/amax/xzq/connectplay-local-capacity93-v1-20260906`，实测从候选 CPU 20–23 选择空闲 20 / 21，全部 nice 19 / 每进程 32 GiB。每题 1200 秒纯搜索、600 秒最终独立重放，oracle 45 秒 / 5M 状态、进程 120 秒、最多 100000 轮，整批含准备不超过 2400 秒，启动明确核对不越北京 08:30。RAM / 磁盘底线 64 / 8 GiB。

2026-09-05 21:35:12 UTC 启动，硬限 22:15:13 UTC。监督器 PID 143018 / start ticks 134174939；研究 PID/SID/pgrp 143019 / start ticks 134174968，UID 1000，boot ID `e54ff058-bbb3-49d4-baa4-a5be866519f4`。153 文件 source manifest SHA `9f791431c037131de4b5a297467cd933e477a9be301520ba8ec8698c9f2d8f10`。研究成员的 cwd / CPU / nice / 地址空间上限均在启动后独立核对。

正式终态为 `safe`；完整结果 SHA `b7791f1f9ac1bc1fdded3899edc375bb49f6b14a42cec7370dfccfa9167d3bae`，独立重放 SHA `11d0def642b4dd3693148b7786059804d7a83bc339ecb116ade276a865ac6b18`，核验 123630 个防守状态和 1072069 个攻击状态。146 轮、2970 次局部查询、22359764 个 native 状态；8837 份完整攻击，unknown / heuristic skips 都为 0。纯搜索 96.738 秒，最终独立重放 72.78 秒。守护 297.755 秒后正常 exit 0，剩余成员 0。

标准正证释放目录为 `certificates/defense-local-capacity93-v1/releases/universe-000-capacity93-v1/`：`release.json` SHA `62e046fcfefa432422f8a9a98b614ace5d79208206fdc182ed4bca4abfad7b3f`；`policy.json.gz` 546569 字节，SHA `e9dcdfa2f4a40bf894272540fa75cdcd32407753ca5fe02b9c8a0cd4d9b76eef`。释放记录绑定全部实际坐标、父几何、真实覆盖线、前代差集及完整原证书重放，语义证书 SHA `0223095ff83c42779d72033dd2f28110fe26a8b11cce16fb171574087a29a826`。

终态全证据档案 33961967 字节，SHA `589fb5955fc539a86f851cf778d8e2997911fc1e4349b73f6f357d33020d23e6`，已复制到本机同实验 `deployment-amax77/terminal-evidence.tar.gz`，177 个文件逐项核对并展开。复制后本机仍空闲 195024687104 字节。远端原结果、所有检查点和攻击均保留。

结论仅为这个确切物理块及局部防守游戏的容量下界 93；不声称容量最优，也不构成完整平面防守。容量 94 已在另一个冻结目录启动。
