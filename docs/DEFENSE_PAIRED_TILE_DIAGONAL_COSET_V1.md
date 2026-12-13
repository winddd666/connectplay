# 24 格 paired-block 的第三个指数 2 子晶格

## 遗漏确认

把原十二格平移晶格的 tile 坐标记为 `(m,n) in Z^2`。指数 2 子群都是非零
同态 `Z^2 -> Z/2` 的核，因此恰有三种：

```text
m even,  n even,  m+n even.
```

既有 paired-block screen 的 axis0 和 axis1 分别使用前两种。第三种
`H={(m,n):m+n even}` 此前没有枚举，因而确实存在一个范围缺口。

若原物理平移基为 `u=(a,0)`、`v=(b,c)`，第三子群由 `2e1` 和 `e1+e2`
生成。取 `0,e1` 为两个陪集代表，24 格基本域为 `S union (S+u)`，超晶格的
物理 HNF 为

```text
(2a, a+b, c).
```

它与 axis0 的 `(2a,b,c)` 不同。对本轮 226 个来源 witness，新方向生成的
`paired_cells + paired_lattice` 也没有一项与旧 452 行的存储几何完全相同。

## 完整骨架筛查

独立新工具对原一点边际的 226 个 witness 各生成一份第三方向基本域。全部行均
验证为 24 个不同晶格余类，并各自重新枚举出 96 条 rooted G7。骨架约束只包含
覆盖子句和通用的相交二点 fork；骨架 SAT 不是局部防守证书。

| 范围 | paired witness | 骨架 UNSAT | 骨架 SAT |
| --- | ---: | ---: | ---: |
| 旧 axis0 + axis1 | 452 | 219 | 233 |
| 新 `m+n even` | 226 | 135 | 91 |
| 三种指数 2 子群合计 | 678 | 354 | 324 |

新方向筛查：

- `certificates/defense-paired-tile-diagonal-v1/exploratory-screen-v1/screen.json`
- SHA-256：`df55c80f32e33f736bdf7a637e5ef722010c1592960d682a6972863b2081fb7a`

按同一来源 witness 比较三方向，状态组合为：

| axis0 | axis1 | `m+n even` | witness 数 |
| --- | --- | --- | ---: |
| SAT | SAT | SAT | 49 |
| SAT | SAT | UNSAT | 12 |
| SAT | UNSAT | SAT | 37 |
| SAT | UNSAT | UNSAT | 1 |
| UNSAT | SAT | SAT | 4 |
| UNSAT | SAT | UNSAT | 69 |
| UNSAT | UNSAT | SAT | 1 |
| UNSAT | UNSAT | UNSAT | 53 |

唯一一项“旧两方向都 UNSAT、新方向 SAT”是 class 1533、源 HNF `(3,0,4)`；
其新骨架有 92 个变量、83 个唯一线类，删冗余后的模型含 38 个目标。

新方向骨架的前几名为：

| rank | shape | 源 HNF | 模型目标 | 变量 | 唯一线类 |
| ---: | ---: | --- | ---: | ---: | ---: |
| 1 | 1563 | `(12,9,1)` | 24 | 70 | 56 |
| 2 | 442 | `(12,9,1)` | 24 | 78 | 60 |
| 3 | 2367 | `(12,9,1)` | 24 | 82 | 68 |
| 4 | 1731 | `(12,10,1)` | 25 | 78 | 62 |
| 5 | 2313 | `(12,8,1)` | 26 | 74 | 62 |

## 短 LocalGame 探针

对排名前 12 的骨架做每题 15 秒、五百万状态上限的精确 LocalGame/CEGAR
短探。前 11 项均在 1–10 轮内得到可重放攻击核并排除；rank 12 的 class 2364、
源 HNF `(6,3,2)` 在 15 秒内学习 11 个核后为 `unknown_template_time`。该未决
不能解释为正例。

由于 class 1533 是第三子群唯一新增的骨架可能性，又单独给予 30 秒、一千万
状态上限。它在 14 轮、4,052,029 个局部状态后成为 `excluded_local_games`。
13 个已探案例合计为 12 个精确排除、1 个限时未决、0 个防守候选；另有 78 个
骨架 SAT 行尚未做精确探针，所以当前仍有 79 个未被精确排除的新方向行。

- 前 12 探针清单 SHA-256：
  `fb66bd10cae7d297e69d71e679473251153d3d0dfc5ece4b87964790a4ca453e`
- class 1533 单题清单 SHA-256：
  `4b944cef0673ed8eca13ed83da0322efe8683e1ef30465117ed57093a08fd6c9`

## 独立审计

审计器不导入筛查器的几何实现。它重新构造第三子群 HNF、全部 226 个 24 余类
基本域、96 rooted line 集、骨架 SAT 模型或 UNSAT core，并冷重放两批共 13 个
LocalGame 结果。最终计数仍为骨架 `135 UNSAT / 91 SAT`，探针
`12 excluded / 1 unknown`。

- 审计：`certificates/defense-paired-tile-diagonal-v1/independent-audit-v2/audit.json`
- SHA-256：`fb19a704da1aaf55dce78a1815779841099958649b62c9f2fe580fb65dc58225`

本结果只补齐 paired-block 的指数 2 子群范围。骨架 SAT 是筛选幸存者；未带完整
防守证书的行都不是 24 格局部防守。计算全部在本机完成，没有访问服务器。

## 剩余 79 题冻结批次

现有 91 个骨架 SAT 项中，12 个已有精确排除证书。剩余 79 项已经冻结为下一轮
精确 LocalGame/CEGAR 批次：78 项此前未探，另 1 项是 rank 12 的限时未决，
并继承其 11 个已重放攻击核。准备器重新绑定并回放上述 13 个既有 probe，核对
独立审计 SHA，再逐题重建 24 格基本域和 96 条 rooted line。

- 问题清单：
  `certificates/defense-paired-tile-diagonal-v1/prepared-batch-v1/manifest.json`
- 问题清单 SHA-256：
  `80203f00948668fa8020f86c3b97a4d6d91bf4a8aa3134e04053df16def83ce2`
- 冻结压缩包：
  `certificates/defense-paired-tile-diagonal-v1/deployment-batch-v1/source.tar.gz`
- 压缩包 SHA-256：
  `1e1a12466e9517d39a9347e859e2e386325fbb6701df580c2f159924ff87fdcf`
- 冻结源清单 SHA-256：
  `aa7993a5dad970d8def55ee6c4d23d53519f2da7eeb381b43cb3747ec73515c8`
- 部署元数据 SHA-256：
  `6016c662a92c4f11f0e24911b421d6d33a8d6276829456b0e00696d61be617e3`

每题 120 秒、每次局部搜索五百万状态；固定 8 个 CPU 通道，每个子进程
`nice 19`、单核和 8 GiB 地址空间上限。监督器仅接受当前 amax77 boot ID、
UID 1000 以及 `/home/amax/xzq/` 下的新部署与结果目录，并在启动前及运行中保留
256 GiB 可用内存和 100 GiB 磁盘下限。该批次尚未在服务器运行。

完成结果下载后，用以下入口做独立冷审计：

```bash
PYTHONPATH=. .venv/bin/python -m tools.audit_paired_tile_diagonal_batch \
  --source certificates/defense-paired-tile-diagonal-v1/deployment-batch-v1/source \
  --run <downloaded-run-root> \
  --output <new-audit-root>/audit.json --workers 8
```
