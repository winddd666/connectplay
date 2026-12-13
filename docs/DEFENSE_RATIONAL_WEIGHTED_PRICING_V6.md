# 11026 列权重下的第二轮定价

在第一轮四个native结果及两个运输构件全输入绑定后，对新的11026列集合重新构造两份精确176上界；第二轮四题使用独立目录和完整新权重，旧运行源保持原样。

g0原 wrapper `defense-arbitrary-label-loop-independent-v1/round11026-v2/geometry-000/periodic-bound.json` SHA `62c7193f38372d3f2a1d2fffdb6da0f2ffe0fc980baa389b01ff48dec61938b0`，尺度135、两门槛2179。g1同目录geometry-001，SHA `feab03563e8e90598505d5a08cfc015fe6b94404d82c7f6f51713871dd307c38`，尺度90、两门槛1453。原extended问题和结果全部按wrapper字节绑定冻结。

初值重价全部295份ordinary目标族：原291加第一轮4个正式普通池。metadata SHA `60897ee708e8b4eb6b7b679e4c571c8832cc9925ccb0c7c6d37590b702451aff`。最终选中旧库index155/42或42/155，raw均88，g0得2178、g1得1452；新池全部参与评分，没有因最终仍选旧族而被省略。

2026-09-06 00:15:45 UTC 启动，远端新根为 `/home/amax/xzq/connectplay-rational-weighted-pricing-v6-g0-20260906` 和同名v6-g1。g0研究PID/SID231158/start135138164，super231154/start135138134，CPU24/25；g1研究231157/start135138159，super231152/start135138129，CPU16/17。所选核实测空闲，UID1000、同已核boot、nice19和每进程32GiB地址空间限制均通过身份审计。

新预算为600秒纯搜索、600秒终审、整体1800秒，实际硬截止北京时间08:45:45；新包显式另加08:50截止，用户09:00授权不变。完整96源正负池重放、逐题导入和最终独立核验链沿用。只对runner参数化搜索预算及冻结器的显式截止；数学模块仍为 `354d8a5e…`。新runner SHA `cfd9ce7c89cdb6d0848b4e390eae76f1dfc9c7799bdb48fc979b584a7955a943`，未引入跨批验证缓存。

两个164文件运行时清单：g0 `35d66f5a742f5a1abb441db1a562f84b23471bcf686e0566114188ef5ed65b99`；g1 `21712a3bd626e46714b8e9d6b1aab4d5c3d24e16fbd6a752bea2f44843147249`。对应binding SHA分别 `037a23a04e664211ef75ac8f21c60d20dd9144c12fe34232a89766e2e27339e1`、`41f72293ebd392a25ba4b79b38bb75f41ef235181e1cd0b3cac20e19724aafbd`。

四题均完成独立终审并正式释放，两个守护正常 exit 0、remaining_members 0。g0 整批 434.955 秒，g1 整批 410.463 秒。全部终态为 safe、threshold_reached=true、unknown=0、upper=null；只证明这四份局部防守达到对应门槛。

| 几何 / kind | 精确加权分数 | 门槛 | 实际七线数 | 独立重放 defense / attack states |
|---|---:|---:|---:|---:|
| g0 / 0 | 2195/135 | 2179/135 | 80 | 78590 / 1714331 |
| g0 / 1 | 2179/135 | 2179/135 | 72 | 34931 / 1748891 |
| g1 / 0 | 1462/90 | 1453/90 | 67 | 9698 / 1793836 |
| g1 / 1 | 1464/90 | 1453/90 | 80 | 77832 / 1714590 |

完整普通策略池、原 verification.json 字节、源 result SHA、证书 semantic SHA、实际 targets/cells 和逐线容量均列于 `certificates/defense-rational-weighted-pricing-v6-release-index.json`，SHA `93dfb0d4845ef929d76af39f9883e8a1f688f7e987e4ddebbebdc229291571d3`。这些小文件已在本机逐字节与证书语义核对，不重复大证明。

两份完整终态归档已经复制到本机并冷读全部 223 个文件；每份含 164 个冻结运行时文件、原初值/负池、两题完整结果及全部攻击、完整独立终审、guard/source 身份和 release。每轮重复 checkpoints/attacks 仍保留远端，完整 result 已含最终全攻击池。g0 归档 55,630,228 字节，SHA `277108392115a2c656a0f725b952286d77f7ecd7838c5318b45db13c2a2469d8`；g1 为 55,526,580 字节，SHA `5faa5911c800697afeec3028982df0540cc234a2dc0c422ef7e456ab13a2853e`。本机位置分别为 `certificates/defense-rational-weighted-pricing-v6-g0/g0/deployment-amax77/` 与同名 g1 路径，`local-archive-verification.json` 给出完整冷核结果。复制后空余 193,863,819,264 字节，超过保留 100 GiB 的要求。

加入四份新族后的 11030 库，两几何又取得精确 176 上界；因此这些新增局部能力还没有构成全盘改进。最后一轮准备的 g0 新阈值 727/45、g1 新阈值 2905/180 均保留为 NOT_STARTED，见 `DEFENSE_RATIONAL_WEIGHTED_PRICING_V7_NOT_STARTED.md`。
