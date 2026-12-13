# 从正式 95 继续容量 96

前代在 ≥ 94 问题中实际获得并完整核验了 95，故新问题直接是同一 u0 / geometry0 / kind0 实际块的 ≥ 96；不再重复 ≥ 95。初值证书 SHA `c0ffd633195c33de844ed1ffa0c35ddff17987c80eeea352de8b453ae66d9b97`，前代 result SHA `01ae6daaf64512372ec03abf1f4223fa13433688c7f47fb100c4a29c864644a9` 与 replay `9c76b0271bf5835358ea821c43332c8f903f46a874991041935276b0e3f6336a`。

新问题完整实际坐标 / k / source 与前代相同，`prepared/identity-control.json` 明确记录原问题阈值 94 和已证实际容量 95。问题文件 SHA `e54e4f08a82d51b0298bda26679ef6e3318240aed0848a5ea2ec6b84b0575c9c`，identity `fc93343fff75a489acd785181a9bff42b574657b7ae4736dd5c798e85d252861`，输入 binding SHA `68a44f1ad6a9deed8051593a889d9ae6f7badac76ff1db871eadb6fb8f6c2b39`。153 文件冻结运行时清单 SHA `e1c2a08a26a854c3327c6fbfeb25a085d450c7c048b5764580a80ee75e5a41c1`。

新目录 `/home/amax/xzq/connectplay-local-capacity96-v1-20260906`，2026-09-05 22:21:31 UTC 启动；supervisor PID 165902 / start ticks 134452846，研究 PID/SID/pgrp 165903 / start ticks 134452876；UID 1000，boot ID `e54ff058-bbb3-49d4-baa4-a5be866519f4`。候选 CPU 20–23 实测取 20 / 21，均 0 忙；启动后全部成员 cwd / CPU / nice 19 / 32 GiB 地址空间独立核验通过。

先在注册守护中执行微型正负控制与完整前代正负重放，再导入 11441 份完整攻击。纯搜索 1200 秒、最终独立重放 600 秒，局部 45 秒 / 5M 状态、单进程 120 秒、最多 100000 轮。整个 guardian 2400 秒，硬限 23:01:32 UTC，另在启动时核对不越北京 08:30。RAM / disk 保留 64 / 8 GiB。既有 u2 容量 90 批继续在 24 / 25 核独立运行，所有前代输入和源码不改动。

正式达到容量 96，方向 `[24,20,40,12]`；相对 95 新增 6 条、失去 5 条实际七连线，净增 1。完整独立终审核验 187272 个防守状态和 1711570 个攻击状态，118.505 秒。result SHA `f4d3a7a5634b9b4e6877e43d49c52f5e6771d34441eb25a62600e6fc8df51d2a`，verification SHA `40a0ea8530a97f3af75ef25abdfba0a3afc0c3b10f6fa30b39c4767981a0e4d1`。

3 轮、42 次局部调用、321919 个 native 状态；11469 份攻击，无 unknown / heuristic skips。純搜索 29.63 秒，生成时重放 10.87 秒；先前正负池重放及导入占主要准备时间。守护 420.773 秒后 exit 0，剩余成员 0。

标准释放目录 `certificates/defense-local-capacity96-v1/releases/universe-000-capacity96-v1/`：release SHA `0343478df54708ffb032f42a22e2c249835a3328b33f3a6a9c818184def9fb3c`，pool 858846 字节，SHA `40bbb6706f7d9e70262a1b5ad00b26666267b5b0bf68d72ea7b66eda9a3a0b0f`；证书语义 SHA `32ea1604d7d296a42fed278dc8136c8d79fcb9610537d1a99b5dcebdcacab987`。原完整 proof、父几何、真实覆盖线和前代差集均绑定。

完整终态档案 42046902 字节，SHA `874b1fe83b34f94308edb4ecd5bc722c8b5d70bbf41876f9952dbf4bdd1a9ce4`，177 个源文件与终态证明已在远端和本机逐项核对并展开；本机副本位于同实验 `deployment-amax77/`。原检查点和单独攻击不删除。

容量 96 是此实际局部块的下界，仍需全局几何覆盖验证，不能直接当作完整平面防守。下一份新问题为 ≥ 97。
