# 正式 96 后的容量 97 试验

以实际 u0 / geometry0 / kind0 容量 96 证书作安全初值，继续完整交集候选域的 ≥ 97 问题。前代完整 result SHA `f4d3a7a5634b9b4e6877e43d49c52f5e6771d34441eb25a62600e6fc8df51d2a`，独立 replay SHA `40a0ea8530a97f3af75ef25abdfba0a3afc0c3b10f6fa30b39c4767981a0e4d1`；初值完整证书语义 SHA `32ea1604d7d296a42fed278dc8136c8d79fcb9610537d1a99b5dcebdcacab987`。旧覆盖不固定，允许安全能力交换。

新问题逐实际 cells / k / source 重建并与前代相同；文件 SHA `9aca0b32134555456476d1c0f8c0ba839ace0b5fc535d59b8b06f73c8d97c9b8`，identity `9a6fbf342a02b00b6beb44317c642e9b2949e1ed20c2ef077dbe6dd5d83075e8`。输入绑定 `f1dde8a0a7f7945c5f57b960d94420173098a45c88b44bd133c1c8ea6086fc05`，153 文件运行时清单 `ef21d240ff61690e1e06efc0f009d39876b3d8fb96d26de203957d4c8a75964a`。全部本机准备在 `certificates/defense-local-capacity97-v1/`。

远端新目录 `/home/amax/xzq/connectplay-local-capacity97-v1-20260906`，2026-09-05 22:35:45 UTC 启动。监督器 PID 168523 / start ticks 134538147；研究 PID/SID/pgrp 168524 / start ticks 134538177；UID 1000，boot ID `e54ff058-bbb3-49d4-baa4-a5be866519f4`。本次从 20–23 候选实测选 CPU 21 / 22，均 0 忙，没有强行占用其它核。成员的 cwd、affinity、nice 19 和 32 GiB 地址空间上限已独立检查。

新守护先跑微型正、负、unknown 控制，然后重放前代全部正负证据。搜索 1200 秒、独立最终重放 600 秒，局部 45 秒 / 5M 状态 / process 120 秒，最多 100000 轮。guardian 整体 2400 秒，硬限 23:15:45 UTC，并在启动核对不越北京 08:30；RAM / disk 保留 64 / 8 GiB。原 u2 容量 90 批已正式结束，本批不更改任何旧源码或输入。

正式终态为 `time_limit`：纯搜索 1212.791 秒，共 1303 个候选，所有已查询候选都得到 unsafe 证据，unknown 0；没有找到容量 97。最佳仍为已证容量 96，方向向量 `[24,20,40,12]`，`capacity_upper_bound=null`，不能据此排除 97。共 27599 次局部调用、132216377 个 native 搜索状态，最终完整攻击池 29838 项。

独立终审通过，检查攻击 4259756 状态和防守 187272 状态，用时 297.889 秒。完整 result 为 18723579 字节，SHA `70d8c81bd3537578c23ea4047c700000aeee088038b787cb3a5cb809dd86e793`；replay 为 886 字节，SHA `305a9d04348c6050d310bdf6eaab05aa6e1262e8a4dc5b7eb4c5d0dbe546238a`。守护在 1789.860 秒正常 exit 0，研究 session 168524 剩余成员 0；停止这个标量方向的无反馈重复预算。

完整运行源码、输入、正负证明和终审共 174 个文件已归档：`terminal-evidence.tar.gz` 为 53970513 字节，SHA `0ca4d89b8779f40547b44520b9d79121a0552f193dd75df4663abd0cb72ca40f`。本机 `certificates/defense-local-capacity97-v1/deployment-amax77/` 保存压缩包、清单及冷核验后的完整解包；逐轮重复证据仍在远端原目录，未删除。新全局有理权重搜索使用独立新题；单块总计仍不代替全局覆盖证明。
