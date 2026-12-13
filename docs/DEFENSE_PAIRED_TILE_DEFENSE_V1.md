# 二十四格配对晶格块防守探索

这条分支把两个相邻的十二格晶格块交给同一个局部响应者，直接越过“每个十二格块独立响应”的限制。输入是单点边际仍可行的 143 个形状类、226 个 `shape × HNF` 证人；每个证人分别沿两个抽象晶格基方向配对，因此共有 452 个二十四格统一局部策略问题。

## 配对几何

原晶格 HNF 基为

```text
v1 = (a, 0),  v2 = (b, c),  ac = 12.
```

沿第一方向配对 `S ∪ (S+v1)`，子晶格 HNF 为 `(2a,b,c)`；沿第二方向配对 `S ∪ (S+v2)`，子晶格 HNF 为 `(a,2b mod a,2c)`。独立 residue/owner 重建确认全部 452 个合并形状都恰含 24 个不同子晶格余类。每个问题均从 24 个根格点和 4 个 G7 方向重建出 96 条 rooted 线轨道。

## 完整骨架筛选

第一层 SAT 只加入两类严格必要约束：每条 G7 至少有一个可保护的二十四格交集，以及两个共享格点的二元交集不能同时受保护。后者由 Maker 先占共享点、再形成二叉威胁直接推出。

452 个方向的结果是：

| 状态 | 数量 |
| --- | ---: |
| 存在纯单点线 | 0 |
| 覆盖加二元叉击骨架 UNSAT | 219 |
| 骨架 SAT，需完整 LocalGame | 233 |

独立冷审重新生成了全部几何和条款；219 份保存的 UNSAT core 各自重新求解仍为 UNSAT，233 个保存模型逐条满足覆盖与二元叉击约束。

- screen：`certificates/defense-paired-tile-defense-v1/exploratory-screen-v1/screen.json`
- screen SHA-256：`472c3b86b7f85b95f6a1b432f8067151674bb1ee4a6643e5550814e9daddb479`
- 冷审：`certificates/defense-paired-tile-defense-v1/independent-screen-audit-v1/audit.json`
- 冷审 SHA-256：`ee5bc0193754cdb5f0ff9cc8de8bbf493ced535311b34911c114ee01ae9c0330`

骨架 SAT 只表示必要条件暂时相容，不是防守方案。

## 二十四格精确 LocalGame

按骨架模型规模排序后，前 40 个问题都进入 residual LocalGame/CEGAR。最初 15–20 秒短跑排除 39 个；唯一超时项是 shape 2364、HNF `(6,3,2)`、axis 0，它在学习 11 个攻击核后停止。以这 11 个核续跑，新增 3 个核后也完成排除。随后用于冻结流程的第 41 个无种子问题同样学习 23 个核并完成排除。

随后首批正式 amax77 批次覆盖全部 233 个骨架 SAT 问题。72 题得到 `excluded_local_games`，其中 41 题由本地种子直接闭合、31 题在服务器新完成；160 题为 `unknown_template_time`，1 题为 `unknown_local_budget`，没有 candidate。批次全部正常退出并回收，未触发硬超时，冻结源运行前后 SHA 不变。专用冷审逐题重放 result、seed prefix、攻击证书和最终 SAT/UNSAT，结果为：

| 首批正式状态 | 数量 |
| --- | ---: |
| `excluded_local_games` | 72 |
| `unknown_template_time` | 160 |
| `unknown_local_budget` | 1 |
| `candidate` | 0 |

加上骨架反证，严格排除数为 `219+72=291/452`，剩余 161 个方向、122 个形状类需要续跑。按原形状的所有 HNF 证人和两个方向合并后，已有 21/143 个形状类在这种配对统一策略范围内完全排除：

```text
1029, 1518, 1533, 1550, 1554, 1563, 1569,
1572, 1583, 1679, 1790, 1799, 1815, 1948,
1952, 1965, 2333, 2337, 2386, 2444, 2530
```

所有已学攻击证书均由 Python residual checker 重放，最终排除还会重新建立覆盖 SAT 并检查学习条款后的 UNSAT。关联单元测试、residual 测试与 lattice-cover 测试共 25 项通过，定向 Ruff 通过。

## amax77 冻结批次

全部 233 个骨架 SAT 问题已经统一冻结；其中 41 个带入本地得到的 282 个可重放攻击核。guard 固定为 8 个 `nice 19` 单核子进程、每题 15 秒、每子进程 8 GiB 地址空间，并检查 amax77 boot ID、UID、`/home/amax/xzq` 新输出目录、内存/磁盘/负载门槛、子进程回收和运行前后源文件 SHA。

- archive：`certificates/defense-paired-tile-defense-v1/deployment-v2/source.tar.gz`
- archive SHA-256：`4e61abc87d7092404cd2685adf21324a0d6d2e2dd06037931f0bca5dcf46bb41`
- source manifest SHA-256：`46274b75b16bc735ce73ea4e20e0b53572f06ab45048715f943120546309e7db`
- prepared manifest SHA-256：`7cbff245efb34c1fd3cf015a60a1ed73c6d89e0c70e4cca037675ed07415d812`

冻结单案及独立 verifier 的有种子、无种子路径都已本地冒烟；guard 在非 amax77 本机环境按预期拒绝启动。

首批正式结果：

- remote archive SHA-256：`dc641d93d15ff4d4c586d77a359e1216201f12626cea91c33053fc35fd40e61f`
- batch summary SHA-256：`ed2acdb0a15ed368160f2400887e3c09e0cc8a04aa9e13f4da3a968837963cc6`
- 独立冷审：`certificates/defense-paired-tile-defense-v1/deployment-v2/independent-audit-v1/audit.json`
- 独立冷审 SHA-256：`49fe30666fa4014c2e47df86563b3af2237063d8b7e3c800bc6845bb0e87b5ed`

## 161 题续跑批次

续跑输入逐题绑定首批 result SHA，并复用全部 learned cores。两条本地短冒烟又产生 7 个可重放核，最终冻结输入共有 3,935 个 seed cores。160 个 `unknown_template_time` 问题使用 120 秒和 5M states；唯一的 `unknown_local_budget` 是 shape 767、HNF `(2,0,6)`、axis 0，单独提高到 20M states。每个本地进程仍受 8 GiB 地址空间限制。

续跑 guard 固定 amax77 boot ID、UID 1000、8 个 `nice 19` 单核子进程和 `/home/amax/xzq` 下的新输出目录，并保留首批相同的内存、磁盘、负载、子进程回收与运行前后源 SHA 检查。普通 5M 和特殊 20M native 路径均已本地冒烟；最终冻结输入的 manifest、两类 problem 和 seed replay 通过，guard 在非 amax77 本机环境按预期拒绝。

- archive：`certificates/defense-paired-tile-defense-v1/deployment-retry-v2/source.tar.gz`
- archive SHA-256：`d6a02fcd5c8f0ac1722c0a1bc4a4b76aa847009e76eb8b1cd559661e33074445`
- source manifest SHA-256：`fabf6be8d9abd12a290944e1e3cd7a2e8094012fb8858953f89370fe22582e01`
- prepared manifest SHA-256：`1a27c0bce2ba526895d636e9f73804b95f1bd6d836952ba5576f72d665cd34e3`

## 结论边界

这里研究的是同一个安全二十四格策略在所得指数 24 平移铺面上重复使用。它确实允许原来一对十二格块之间协同响应，但不涵盖不同二十四格块采用异质策略、超过两个块的响应组、非这两个基本方向的其他分组，或全局不受限防守。任一以后出现的 `candidate` 只有在完整防守证书重放并验证覆盖后才是正面方案；`unknown` 和骨架 SAT 都没有这种含义。
