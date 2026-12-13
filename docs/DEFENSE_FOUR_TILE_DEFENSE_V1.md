# 四块联合响应的 48 格晶格初筛

这条探索把同一十二格平移砖的四个余类合并成一个 48 格局部响应域。对抽象源砖
晶格 `Z^2`，指数 4 子群的 HNF 基 `(A,0),(B,C)` 满足 `A*C=4`、
`0<=B<A`，因此共有七个：

```text
(1,0,4), (2,0,2), (2,1,2),
(4,0,1), (4,1,1), (4,2,1), (4,3,1).
```

初筛覆盖单点边际首层优先留下的 226 个 `shape × HNF` 见证、143 个形状类，
总计 `226 × 7 = 1,582` 个四联块几何。每个基本域均为指数 48 晶格的完整余类
横截集，并重新枚举 192 条 rooted G7 线。

骨架只要求每条 G7 至少有一个可保护交集，并排除共享格点的两个二元目标同时受保护。
结果为：

| 抽象 HNF | skeleton SAT | skeleton UNSAT |
| --- | ---: | ---: |
| `(1,0,4)` | 137 | 89 |
| `(2,0,2)` | 183 | 43 |
| `(2,1,2)` | 174 | 52 |
| `(4,0,1)` | 102 | 124 |
| `(4,1,1)` | 97 | 129 |
| `(4,2,1)` | 106 | 120 |
| `(4,3,1)` | 100 | 126 |
| 合计 | **899** | **683** |

独立冷审工具 `tools/audit_four_tile_screen.py` 不调用初筛的四联块构造或线枚举函数。
它独立枚举七个指数 4 HNF、重建全部 1,582 个 48 格横截集和 303,744 条
rooted 线，并核对原 226 份边际证明的哈希与内容绑定。随后它重新构造覆盖条款和
357,936 条相交二元目标条款，验证 683 份 UNSAT core（共 13,219 个 core
条款）及 899 份 SAT model（共 86,666 个选中目标），同时重建全部 899 行排序。

- screen SHA-256：
  `f451d9dc0fe6275642b6b0b08880210ae11e4c36c44a7b6abb6961e259502fc8`
- audit：
  `certificates/defense-four-tile-defense-v1/independent-audit-v1/audit.json`
- audit SHA-256：
  `af52afd455f911b004be88868746eb4970503f6590baae517986bba30a0291d3`

## 前 12 个精确局部博弈

按骨架模型目标数、目标变量数和线类数排序后的前 12 行，使用静态
`residual-hypergraph-potential64-v1` 引擎各运行 15 秒，状态上限为五百万，
攻击核缩减上限为十万。结果为 8 个 `excluded_local_games` 和 4 个
`unknown_template_time`，没有候选防守。

独立 probe 冷审重新绑定 screen、前 12 行排名、probe manifest、每份压缩结果和
静态 native 审计。它使用独立四联块几何重建每题的 48 格横截集与 192 条 rooted
线，逐一重放 45 个 wide 攻击证书、共 1,301 个证明状态。八个排除项在重新加入
攻击核后全部独立得到 UNSAT；四个限时项的剩余覆盖公式仍为 SAT，因此继续保持未知。

- probe manifest SHA-256：
  `e56ef22ff52230c8243cc9c3ff2547f89bec614338bc3c04000313f9064cc277`
- probe audit：
  `certificates/defense-four-tile-defense-v1/exact-probes-top12-v1/independent-audit-v1/audit.json`
- probe audit SHA-256：
  `9c2d995e004b5f9406e8553899b0c571e3f3f7021b9e71546499871be278b485`

这仍是优先来源范围上的必要条件筛查。899 个 SAT 行没有构成局部安全防守；当前范围
也没有穷举四块联合响应允许后可能重新进入考虑的全部十二格源形状。

## ranks 13--899 冻结批次

前 12 题之后的全部 887 个 skeleton-SAT 行已经冻结为逐题压缩问题，rank 连续覆盖
13--899。每题固定使用经独立审计的静态
`residual-hypergraph-potential64-v1` 可执行文件，限时 15 秒、五百万状态、十万攻击核
缩减状态和十万轮。prepared manifest 同时绑定 screen、screen audit、top12 manifest、
top12 audit、portable native audit、native 和逐题工具 SHA；UNKNOWN 只表示未决。

部署 runner 只接受 amax77 的固定 boot ID 和 UID 1000，source 与 run 必须位于
`/home/amax/xzq`。它使用八条 `nice 19` 固定单核 lane，对每个子进程设置 8 GiB
地址空间上限，并在启动前与运行中检查 256 GiB 可用内存、100 GiB 可用磁盘和负载
门槛。启动时另以 `/proc/stat` 采样 0.5 秒，只选 busy fraction 不超过 20% 的核，且
显式保留 CPU 0、1、4、5 给已有 strip 任务。冻结包不包含删除操作。

- prepared manifest：
  `certificates/defense-four-tile-defense-v1/prepared-ranks13-899-v1/manifest.json`
- prepared manifest SHA-256：
  `c8cd54130ceab09f6de6a41f22460ac1a0a96289b7868c83a3ab191d172669d5`
- 最终部署元数据：
  `certificates/defense-four-tile-defense-v1/deployment-ranks13-899-v4/deployment.json`
- source manifest SHA-256：
  `6b34ec9f74f967586f9f1824229b509baf237636997ecd966ec1c17f965a97ff`
- `source.tar.gz` SHA-256：
  `42fc928a8f4afc7951c7a62ecbc1e66f369e7330437fe5c03236ad346436c6b3`
- deployment SHA-256：
  `ceae15cd07584cfffc1ef1a6fef40967c75f462e4967ebb729358cfa80384211`

普通环境 rank 13 smoke 在时限内保持 `unknown_template_time`，其七个攻击核均通过独立
重放。最终 v4 所含 case/verifier 与 v3 相同；v3 冻结环境的独立实跑找到九个攻击核
并得到 `excluded_local_games`，随后 v4 冷审同一不可变结果；冷审
重放 2,016 个攻击状态后确认剩余覆盖公式 UNSAT。第二次从相同输入冻结得到完全相同
的 source manifest、archive 和 deployment 哈希。本机 runner guard 也在创建运行目录
之前按预期拒绝执行。supervisor 接管 `SIGINT`、`SIGTERM` 和 `SIGHUP`，收到信号后
设置共享停止事件；各 lane 随后终止自己的独立 session 进程组并回收直接子进程。
本地窄测实际触发了三种信号，并确认 session leader 与孙进程均已终止。

正式 ranks 13--899 批次随后在 amax77 完成全部 887 题：118 题得到攻击证明并使剩余覆盖公式
UNSAT，768 题达到模板时限，1 题达到局部状态预算，没有候选防守。与前 12 题合并后，899 个
skeleton-SAT 四联块中共有 126 个被精确排除、773 个仍未知。远端归档 SHA-256 为
`df808c1e32a914a0a5b85ced388b20727373d17820f120d650928dbb36dc038f`。

本机独立冷审重新绑定全部输入、冻结源码、生命周期和 7,939 个攻击 core，并重放所有排除证明；
887 题状态计数与远端一致。审计文件
`certificates/defense-four-tile-defense-v1/deployment-ranks13-899-v4/remote-run-r1/independent-audit-v1/audit.json`
SHA-256 为 `66a7bd92275bbee31effaabe7af0ffa62a6b3289349fe0aef061a52b4955874f`。

这些攻击 core 又产生了 731 个尚未被既有 3--7 目标库包含的 4--8 目标候选类型；它们仍须完成
逐删最小化、Maker 树证明和跨 24/36/48 格重放，之后才能作为新的通用结构排除规则使用。
