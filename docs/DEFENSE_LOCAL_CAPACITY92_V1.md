# 已证单块容量 92

对已经严格扩展 90 覆盖的 91 构件，再独立建立同一横排 phase 0 / kind 0 / 24 格实际块的容量 ≥ 92 问题。91 是安全初值和已重放负证据来源，不固定其目标或未声明能力。完整交集域、仅完整攻击进入 proof_solver、unknown 不形成上界等规则不变。

amax77 `/home/amax/xzq/connectplay-local-capacity92-v1-20260906`，2026-09-05 21:20:15 UTC 启动。监督器 PID 140118 / start ticks 134085212；研究 PID/SID/pgrp 140119 / start ticks 134085242，UID 1000，boot ID `e54ff058-bbb3-49d4-baa4-a5be866519f4`。守护实测从 20–23 选择空闲 CPU 20 / 21，全部成员 nice 19、32 GiB 地址空间上限，cwd 为新 xzq 目录；RAM / 磁盘底线 64 / 8 GiB。

整个守护 2400 秒，硬限 22:00:15 UTC，启动明确核对不越北京 08:30。控件、91 完整源结果的新重放、1200 秒纯搜索及最多 600 秒最后独立核验都在同一守护内；oracle 45 秒 / 5M 状态，进程 120 秒，缩减预算 100k 状态，最多 100000 轮。每个完整攻击立即保存，完整检查点每 30 秒或终态/新 unknown 保存。

153 文件 source manifest SHA `4a739f5afb243851b1a8b0b36cff577c77621c5cd0268b75a876c46445a21fe1`；输入绑定 SHA `8bf8e7c55d1559e61c28d8ff1f216d0961d42b48e8569aa209c142a52a438a89`。新问题文件 SHA `a2c86cb3279258150c71512880975684fb8fe2610bbd406229ff0d5fad309c21`，问题 identity `cf4974b14006f29528cbaf2fa8950be2ffecfa14e5e508dc9249b00b9e26722c`。

模型仍为 `29b747e556b0dcdc6f948f3c76efcd22cee204894746d5273025abccdb0bc833`；新控制器把源 91 的全部字节 SHA、实际初值证书、同一几何和新阈值正好加一逐项核对。原 91、90、89 与加权批的任何运行输入均未更改。正式结果位于 `result/`，必须在结果及最终独立重放身份一致后签出。

## 正式达到 92

第 22 轮达到容量 92，方向 `[24,10,40,18]`；435 次局部调用、5079530 个原生状态，纯搜索 31.182 秒。完整防守证书 145760 个状态，最终独立进程重放全部防守及 763392 个攻击状态，53.684 秒。无 unknown 或跳过。守护以 exit 0 / remaining_members 0 正常结束，209.296 秒。

本机释放在 `certificates/defense-local-capacity92-v1/releases/universe-000-capacity92-v1/`。`release.json` SHA `a3f91c55a6156b292f4f2614298dcaa02c2e318262cc287705e72b7b38a05d6a`；完整标准 `policy.json.gz` 674212 字节，SHA `fae16759d1e1390637adacec288f3b82f5a34e9ddcca195892e25a16893c52c5`。原 `result/result.json.gz` SHA `a9a5772a80488b2acdda49c50acb9987100f940fc4770e1660f53dfa996af778`，最后 `verification.json` SHA `d2e48f30bc3698fa1f1ab7e1d42ea3d7790e819b4ec6c10b17b81515b139baec`。

实际目标是 `[320,81920,2621440,273,292,546,584,1092,2184,1118208,2236416,4472832,8945664,15,240,3840,61440,983040,15728640]`，排序去重 identity `9c8687402b0589ef6290f062c0dd841c008b6d18a63a0ba4dc6f52b97e390350`，完整证书 identity `a347ae8b6bf5ab763fa8163acdfab1ba47c75de61ae6961c7a3411483bf312b8`。相对已证 91，把目标 4416 换成其子目标 320，新增同一物理目录的线 15，未损失原覆盖；这是又一次严格扩展。它依然是局部防守构件，不是全棋盘完整方案。

终态完整归档 `certificates/defense-local-capacity92-v1/deployment-amax77/terminal-evidence.tar.gz`，32893086 字节，SHA `52140d7883c02c69dfb827083ba242b85d22e6b6c9d57dc5a311eeb1dc25aad9`。177 个冻结源、绑定输入、完整终态正负证明和最终核验文件在本机逐个 SHA 检查；源完整证明的重放在原守护内进行，本机仅检查字节和输入绑定。
