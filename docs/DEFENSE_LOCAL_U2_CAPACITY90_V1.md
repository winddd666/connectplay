# 第二种物理块的容量 90 有界试验

以已证第二份容量 89 为初值，独立搜索 universe2 / geometry2 / vertical-phase0 / kind0 的容量 ≥ 90。初值实际方向计数 `[24,16,31,18]`，证书语义 SHA `49dd14d159fa928d379fcdf949bd454d38496d698e7f89db39c6b43f5064f5d1`。完整来源为 `connectplay-local-capacity-v2-20260906/results/universe-002/`：result SHA `287cbe4265f5b6d2aace421490d7e24a5fa248c9591ada764add25a42d13f340`，已核验 replay SHA `332278e59bdeff7ef11de6ebf73efdd587c4a2a4216c5bdbc786fa7bdd0306e3`。

本机准备目录 `certificates/defense-local-u2-capacity90-v1/`；`prepared/identity-control.json` 逐坐标重建了原 cells / k / source，确认与 u0 不同而与这个 predecessor 完全相同。问题文件 SHA `c0fa0a6cadb4a29588bd1afdbc51addd44065974fd9f90b10fdcdb79587618dc`，identity `08976337b8ebfb2d0fe5e188d322c7f06f5dee7ec3b64c8f99af32ebaa897125`。通用 `run_capacity_step.py` 原本没有 u0 硬编码，无需修改；它拒绝与 predecessor 不同的完整问题、实际证书或重放绑定。

新运行时从已经完成的容量 93 冻结源码逐文件校验复制，正负证据则绑定实际 u2 来源，二者路径明确独立。153 文件运行时清单 SHA `dec9d3af161a69daf443a4ea9a2d72465813c245d4bea0f2134a5d6f478ec724`；输入绑定 SHA `1400ca5c36c792a5deeec1b185b3a9063fd95f534586e5ca89b4493eade13599`。

远端新目录 `/home/amax/xzq/connectplay-local-u2-capacity90-v1-20260906`；2026-09-05 22:08:00 UTC 启动。监督器 PID 150756 / start ticks 134371712；研究 PID/SID/pgrp 150757 / start ticks 134371742；UID 1000，boot ID `e54ff058-bbb3-49d4-baa4-a5be866519f4`。候选 24–31 实测选择 CPU 24 / 25，均采样 0 忙。每个成员 cwd / CPU / nice 19 / 32 GiB 地址空间上限已核对。

纯搜索 1200 秒、最终独立重放 600 秒；local oracle 45 秒 / 5M states / process 120 秒，最多 100000 轮。守护含正负控制和完整前代重放不超过 2400 秒，硬限约 22:48 UTC，不越北京 08:30；RAM / disk 保留 64 / 8 GiB。微型正、负、unknown 控制已通过。仅开展这一轮有界试验，未决不能当攻击或不可行证明。

本题正式达到容量 90，方向 `[24,17,31,18]`。相对第二份 89 只把目标 `1196050` 加强为其真子集 `1196048`，实际覆盖 gain `[133]` / lost `[]`；其余原目标保留。因此这次是保留全部旧覆盖的严格改善。

完整 result SHA `1d6a75de798b7dc6dd8c83afa72f2be4be85e6096b864cfc4eca1abea0e6aea0`，独立 verification SHA `f7b8eeda3b106d10af60356967fe71789a5858af7ddc515a907180b7dee99395`，核验 939533 个防守状态、3346374 个攻击状态，264.274 秒。183 轮、3834 次调用、68333183 个 native 状态；29082 份完整攻击，无 unknown / heuristic skips；纯搜索 350.598 秒。守护 1161.531 秒正常 exit 0，剩余成员 0。

标准释放目录 `certificates/defense-local-u2-capacity90-v1/releases/universe-002-capacity90-v1/`：release SHA `dc6f3845ace1811b340684d7fa4d8f161d9adbd75175b3b7099eeac8f6740ac3`，pool 4856842 字节，SHA `e95c54139415556fed62b90220a90b70e19a77c024ac111d1a9adbc9b77c2eae`；证书语义 SHA `5fe0105bb4b9b2c793dd522641236fd91024aa0c62b4c870e73dc2ed315189fc`。完整档案 69716756 字节，SHA `8c1e4d53e045a38ee9dd2cc4318cb31c7bc58ff532339ed45fc90930bcfeb796`，远端与本机 177 项全部校验并展开，原文件均保留。完成后本机仍空闲 194653487104 字节。

这个有界分支已完成，不自动追加 u2 门槛搜索。新能力交给全局真实几何组合；没有完整平面防守结论。
