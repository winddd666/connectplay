# 已证单块容量 90

横排 phase 0、kind 0 的同一 24 格实际块，已经从容量 89 提高到 90。四方向容量为 `[23,10,40,17]`；完整防守证书有 197788 个核验状态，最终独立进程又重放了全部防守和 700160 个攻击状态。这个结果是新局部构件，不是无限棋盘的完整防守。

## 正证与来源

本机 `certificates/defense-local-capacity90-v2/releases/universe-000-capacity90-v1/` 中，`release.json` 保存全部实际目标、完整物理线目录、格点标签、父几何和完整源报告，SHA 为 `27a9b98a00460f3757a160a5c71c4d9c5be846a918f155321f85fcb0381fdff1`。标准完整证书池 `policy.json.gz` 的 SHA 为 `78f116afbb43097f801734ff20c152bf5c9e8769cd22120abdeb8077bdea923f`。

```json
[81920,2621440,273,292,546,584,1092,2184,4416,1118208,2236416,4472832,8945664,15,3840,61440,983040,15728640,65776]
```

排序去重目标 identity 为 `06bc205c2829c29702635ea00504b4f2909f381ad56a33dc4d76b5c9fe36ffc6`，完整证书 identity 为 `2c44f6ad55921bbac76c4941b00f61e7b7096f10fbfb81c73ef146613b132b82`。实际块仍为 geometry 0 / `horizontal-phase0` / kind 0 / tile `(0,0,0)`，父文件 SHA 为 `3d3b9d29d4e7144a8e77273a5ff227576901a78b88c3a9138a883cd2e8976ed9`。新阈值问题 identity 为 `ec9dbbe959747b5ed593650762ff097a8d2497246b48ceaa49cad1bbbfb65b39`，与旧 89 问题分别绑定。

远端完整结果在 `/home/amax/xzq/connectplay-local-capacity90-v2-20260906/result/result.json.gz`，SHA 为 `57cd1317d5b127bf518ae3cce7f5dd9b346b838fddd9f266714562ce479a06ea`；最终 `verification.json` 的 SHA 为 `378ec86db0796fb79977b3717603a7169673bb787e06a01b0f8ae46b2da58e60`。

相对已证 89 初值新增七条实际线、失去六条，净增一条。对应同一物理目录的 gain 索引为 `[25,33,37,47,51,73,96]`，loss 为 `[55,57,59,61,63,66]`，不声称严格包含旧覆盖。

## 冻结执行与完整终态

第一份部署目录 `connectplay-local-capacity90-v1-20260906` 因 CPU 22 / 23 的实时空闲预检不足被正确拒绝，没有研究子进程或计算；保留原记录。随后另建 `connectplay-local-capacity90-v2-20260906`，2026-09-05 20:31:40 UTC 启动，实测选择 CPU 24 / 26。

监督器 PID 122594 / start ticks 133793707 / SID 122594；研究 PID/SID/pgrp 122597 / start ticks 133793738，UID 1000，boot ID `e54ff058-bbb3-49d4-baa4-a5be866519f4`。所有成员 nice 19、每进程 32 GiB 地址空间上限；RAM / 磁盘底线为 64 / 8 GiB。整批上限 2400 秒，硬限 21:11:40 UTC，且显式核对不超过北京 08:30。

153 个冻结文件的 source manifest SHA 为 `de07a8efbf9697b56e1b6af94d53a61781c02bbd8851ebcb209eef7b16d16a95`，输入绑定为 `2e49684259156782e4c61f1765b328728e856cdbd4dac5c7a4b13f921286ebf5`，模型保持 `29b747e556b0dcdc6f948f3c76efcd22cee204894746d5273025abccdb0bc833`。源 89 完整结果在新守护内再次重放，随后只作为安全初值及 2697 个已证攻击输入；没有固定旧目标。

333 轮、6636 次局部调用、70431576 个原生搜索状态后找到 90；纯搜索 222.785 秒，最后独立重放 52.104 秒，无 unknown 或启发式跳过。完整守护以 exit 0 / remaining_members 0 正常结束，315.841 秒。

本机终态归档 `certificates/defense-local-capacity90-v2/deployment-amax77/terminal-evidence.tar.gz` 为 31088419 字节，SHA `fe9fbb85ea784f9bd586ce33da2ebc9d5cd80dd1f01a142ebb9edeb4980e7e0b`。全部 177 个冻结源与终态文件均按独立 manifest 核对，保留完整正负证据，不在本机无预算重复大证明。

## 物理意义

第三方逐坐标复算全部 212 个实际块：容量最高 90，共 46 个达到；其余分别为 82、79、77。报告 `certificates/defense-policy-capacity-v1/capacity90-first-policy-geometry.json`，SHA `7f4f647628474d694765aa02f4b2a9d1eb7e2751e750c547af3a417dd1dabfea`。

这个新族将原 33 条周期线的第一种块能力从 5 提到 6，得分为 6 / 11，因此原权重见证只能给出新库上界 177。另一次独立全局诊断重新找到 58 条线的见证、最大能力 17 / 25，仍把含三个新族的有限 283 库约束在 176 / 192；不能据此排除新的局部能力。下一步分别探索容量 91 和新 58 线权重下的 18 / 26 门槛，使用新的问题绑定和冻结目录。
