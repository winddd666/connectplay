# 容量 94 的独立冻结搜索

本次容量 ≥ 94 问题直接得到容量 95 的安全策略，方向计数 `[24,20,40,11]`，完整独立终审已通过。相对初值 93 新增 15 条、失去 13 条实际七连线，净增 2。93 只作安全初值，全部实际完整交集仍为候选。新进程先重放 93 结果内全部正负证明，再导入攻击；不修改前代源码或输入。

本机准备目录 `certificates/defense-local-capacity94-v1/`。问题文件 SHA `5ac125c2e0e57d7fdf418808543203af040302a2e7b9c8271f995a7c5c7676e3`，问题 identity `8abecbc62bf244dec402cef8e039ca8d3267d2c767d1449bb0f52765127c59b3`；输入绑定 `fb7f09a2c7447cdbfa8a4eb747248caf0b77ec86a6bfcf6b929133d7421f57e0`，153 文件运行时清单 `a5b1993986ffe035bce98896bf20b414fbfc1a069baf968f722578bf5ed29d42`。

远端新目录 `/home/amax/xzq/connectplay-local-capacity94-v1-20260906`。2026-09-05 22:07:59 UTC 启动；监督器 PID 150697 / start ticks 134371616；研究 PID/SID/pgrp 150700 / start ticks 134371646；UID 1000，boot ID `e54ff058-bbb3-49d4-baa4-a5be866519f4`。从 20–23 候选实测选择 CPU 20 / 21，采样均为 0 忙；所有成员 cwd、nice 19 和每进程 32 GiB 上限已独立核对。

纯搜索 1200 秒、最终独立重放 600 秒，local oracle 45 秒 / 5M states / process 120 秒；最多 100000 轮。整个守护含准备 2400 秒，硬限约 22:48 UTC，启动另保证不越北京 08:30。RAM / disk 保留 64 / 8 GiB。微型正、负、unknown 控制通过，前代重放 72.911 秒。

正式结果 `result/result.json.gz` SHA `01ae6daaf64512372ec03abf1f4223fa13433688c7f47fb100c4a29c864644a9`；独立重放 `result/verification.json` SHA `9c76b0271bf5835358ea821c43332c8f903f46a874991041935276b0e3f6336a`，核验 219056 个防守状态、1709205 个攻击状态，118.999 秒。212 轮、4380 次局部调用、42518817 个 native 状态；11441 份攻击，unknown / heuristic skips 都为 0。纯搜索 190.452 秒，整个守护 481.126 秒后 exit 0，剩余成员 0。

已签出的标准证书目录为 `certificates/defense-local-capacity94-v1/releases/universe-000-capacity95-v1/`，目录名称按实际 95 能力命名，原问题仍明确是 ≥ 94。`release.json` SHA `6ff952c6be9e1cefdb0284d0619438a9947da4c30110727dca45d3549877cf15`；`policy.json.gz` 1035560 字节，SHA `d6dac76d8229e37163086ac80c478260aca4e41c98e4d4628f1c54aa1c7b3791`；语义证书 SHA `c0ffd633195c33de844ed1ffa0c35ddff17987c80eeea352de8b453ae66d9b97`。全部实际坐标、父几何、覆盖差集和完整终审在释放记录内。

完整终态档案 38826671 字节，SHA `9cc1321c29cac0623d3a6b9bddd154f3ab73fc43dea5da6e5211c5f3e0b2c00b`，已复制本机，177 个冻结文件及终态证据逐一哈希检查并展开；本机仍空闲 194860949504 字节。完整每轮检查点与单独攻击仍留远端原处。此结果只证明一个局部块的容量下界 95，不证明完整平面防守；下一题直接从实际 95 初值测试 96。

静态配对审计另存 `static-pairing-family-audit-v1.json`：93 与 95 的实际目标族都不能由单一静态匹配同时保护，完整匹配 SMT 与另一种约束写法独立核对。三目标小核为 `{6,8}`、`{2,5,8}`、`{2,6,10}`：第一目标强制配 6–8，第二只能配 2–5，第三只能配 2–10，矛盾。这只说明这两份已证目标族需要适应性回应，不排除其他静态目标族达到同样标量容量。
