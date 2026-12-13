# 已证单块容量 91

同一横排 phase 0 / kind 0 实际 24 格块已经达到容量 91，并完整保留已证 90 的全部覆盖。新问题把 90 作为已证安全初值，不固定其目标；沿用完整实际交集域和独立重放攻击约束，unknown 不得形成上界。正式结果和证书见下文。

问题文件 `certificates/defense-local-capacity91-v1/prepared/problem.json`，SHA `dee17f53e10795e2b34d185dcfa29bda75b33dfc99fce0d8c53fa3c2930206ab`，问题 identity `876b39d8b0996e83ed087e044b983419ff3a646399d95caa49ed481af1ba8663`。源 90 完整结果及其独立重放、实际初值证书和同一父几何分别绑定；控制器检查新门槛正好为已证初值加一。

amax77 新目录 `/home/amax/xzq/connectplay-local-capacity91-v1-20260906`，2026-09-05 21:04:17 UTC 启动。监督器 PID 137212 / start ticks 133989349；研究 PID/SID/pgrp 137215 / start ticks 133989380，UID 1000，boot ID `e54ff058-bbb3-49d4-baa4-a5be866519f4`。

实测从候选 20–23 选择 CPU 20 / 21，两者采样空闲。全部成员 nice 19、每进程 32 GiB 地址空间上限、工作目录在新 xzq 目录；RAM / 磁盘底线 64 / 8 GiB。整个守护 2400 秒，硬限 21:44:17 UTC，启动再次明确核对不超过北京 08:30。

153 个冻结文件的 manifest SHA `66d39ae62c4122bc44e0e12f9d093a4e5b40d4ad305b1db5d5e2d157aa1ac5cc`；输入绑定 SHA `b4191d4c5fc703eabe7c7d079688ed36ab485b3e31b33d53d31bf78c1baf4021`。模型仍为已经验证的 `29b747e556b0dcdc6f948f3c76efcd22cee204894746d5273025abccdb0bc833`，没有更改旧运行输入。

原生正负及 unknown 控制、源 90 的完整重放、搜索和最终独立核验都在同一守护内。纯搜索 1200 秒，最后重放 600 秒；oracle 45 秒 / 5M 状态，进程 120 秒，缩减预算 100k 状态，最多 100000 轮，初值仅作取值提示。新攻击立即保存，检查点每 30 秒或新未决/终态触发，正式结果在最后核验前已完整持久化。

结果目录为 `result/`。当前状态由 `result/summary.json` 与 `pipeline-exit.json` 给出，正式结论还须核对最终独立重放和守护退出记录。

## 已证 91 的终态

本批第八轮达到 91，四方向 `[24,10,40,17]`；完整防守证书 181609 个状态，最终独立进程重放全部防守以及 713328 个攻击状态。纯搜索 23.613 秒，145 次局部调用、1483363 个原生状态，最后重放 52.322 秒，无 unknown 或启发式跳过。整批以 exit 0 / remaining_members 0 正常结束，199.309 秒。

本机释放 `certificates/defense-local-capacity91-v1/releases/universe-000-capacity91-v1/release.json`，SHA `56f9fbb49c7444f7bf5f9ed1a107ea35890f72770a77df09741fbf4e8bd35f3a`。同目录标准完整 `policy.json.gz` 832984 字节，SHA `88dfd72ee7a4d58f6f84f948bb0ef123db1c467671bc091b372b9b29408748a8`。完整 source result SHA `3613b334414da735ec3732f928b810a577ad9eb635ee6581db2e02d524755de4`，最终重放 SHA `d12e12c530ff95a25bf1253fc346f83aea884cfabd50d88c36c6c58fab3e0a0d`，均保存在相同远端批的 `result/`。

实际十九目标为 `[81920,2621440,273,292,546,584,1092,2184,4416,1118208,2236416,4472832,8945664,15,240,3840,61440,983040,15728640]`；sorted identity `eba23015fd1eaddfddc8b7c38cd655d5b3721b946e142ea543f947c9c029a029`，证书 identity `ae0748e1c40b58a94b8d0a73e85ba62ca24f747787d883764742e2315bfaea6d`。相对已证 90，仅将目标 65776 换成其子目标 240，真实新增同目录线 21，没有丢失任何原线。这次确为相同物理问题下的覆盖严格包含；仍不是完整全局七子防守。

完整终态归档 `certificates/defense-local-capacity91-v1/deployment-amax77/terminal-evidence.tar.gz`，33139650 字节，SHA `a9608be4977540a559e3300a219661a180257cf1d3c1c06c74b5978922305388`。177 个源码、输入、重放和完整终态文件均已在本机逐个核对 SHA；完整 game proofs 在源守护的最终独立进程重放，本机仅做字节和来源验证。
