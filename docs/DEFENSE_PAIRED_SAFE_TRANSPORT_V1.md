# 既有 24 格安全族在 paired 基本域上的搬运筛查

本轮只研究一个构造性问题：能否把仓库中已经证明安全的 24 格 target family，
通过真实坐标同构或任意 24 标签双射，放到三种指数 2 paired 基本域之一，并覆盖
该平移铺面的全部 96 条 rooted G7 线。局部防守安全和物理覆盖始终分开核验；
覆盖分数不用于推断策略安全。

## 安全族清单

`inventory-v4/inventory.json` 绑定了此前 transport-aware 库中的 285 个来源证明、
七份容量 90 以上的正式释放，以及仓库里尚未进入该库的 17 个 standalone 完整
证明族。旧搬运库的 6,688 个标签像没有重复加入：在本题允许任意 24 标签双射
时，它们与相应来源处在同一个搜索轨道。

17 个 standalone 证明在本轮由标准 `verify_defense` 重新完整重放，共检查
1,112,216 个状态。其余来源绑定到原来的完整 proof pool 和既有 full-replay
记录；若找到候选，仍会重新载入对应完整证书再重放。

清单合计 309 个来源条目、306 个不同 target family。对两个族使用通用包含规则：
若强族的某个 target 是弱族每个 target 的子集，则强族在任意共同标签置换后仍
覆盖弱族能覆盖的一切真实交集。79 个族据此带见证删除，保留 227 个搜索族。

- inventory SHA-256：`1068f081271e070d9677fc3673fd2cf55fdcd16732eb7dd9680f87bdebc6b32d`
- search input SHA-256：`b6cd79574494c1a68d8af6ec440387d276346882767a1c886e431d85055fe08d`

## 严格物理坐标搬运

对七个容量 90 以上主族、324 个 skeleton-SAT paired 方向和棋盘的八个 D4 变换，
共检查 18,144 个 `D4 + translation` 映射。源 24 格形状与目标 paired 基本域之间
没有一个完整坐标同构，因此这一最严格的直接套用路径没有候选。

## 静态配对捷径

任意十二对互不相交的二元 target 在抽象局部游戏中都有立即可重放的 pairing
防守。对每个 paired 几何，SAT 变量直接表示 24 个真实局部格点上的 perfect
matching；每条 rooted G7 要求其某个真实 tile intersection 包含一条所选边。

324/324 个问题全部 UNSAT。冷审重新生成每个 24 格晶格 transversal 和全部
96 条 rooted 线，并重新求解全部 matching 问题，结果仍为 324 个 UNSAT。

## 容量 90 以上动态族的任意标签搬运

对容量 `90,91,92,93,95,96` 的 u0 族和容量 90 的 u2 族，单个 SMT 问题同时选择
恰好一个来源族和一个 24 标签双射。每条约束使用真实 rooted 线在各 24 格 tile
中的交集；只有搬运后的完整 target 是某个交集的子集时，该线才算覆盖。

每个方向给求解器 3 秒，两个不相交分片合并后的精确状态为：

| 状态 | paired 方向数 |
| --- | ---: |
| `unsat`，七族全部排除 | 238 |
| `unknown`，没有负面含义 | 86 |
| `sat` | 0 |

审计重新绑定 324 行的形状类、源 HNF、配对子群、paired cells 和 paired lattice，
并冷重放静态 matching 与坐标同构部分。随后对首轮判为 UNSAT 的 238 行逐一建立
新的 24×24 布尔双射矩阵和 target-placement 蕴含，在独立审计 worker 中以每行
60 秒上限再次求解。238/238 均再次得到 UNSAT，最长单次求解 13.704 秒；首轮的
86 个 timeout 没有纳入负面结论，仍全部保留为 UNKNOWN。

- 冷求解合并审计：`high-exact3s-cold-audit-v2/audit.json`
- 审计 SHA-256：`35ac87fff55fd67054744a4acf3673139d233fa88df798a4de9289a9187a85ac`
- 两分片 SHA-256：
  `b2eafefcd17925283c8f4088e7e5251f73c7d212c00d8268b65228201b9700ba`、
  `41443a13118b90e5b98e75fe18f95e85009b157997025b5fb675ea80c6609069`

## 全清单的构造性搜索

专用 C++ 搜索器为每个 paired 几何预计算“搬运 target 掩码到 rooted 线集合”的
精确表，再对标签交换做多起点爬山。首轮覆盖旧 285 来源和高容量追加项的
200,000,000 次评分没有候选；报告过的最好置换经 Python 从物理交集独立复算为
83/96。对 26 个本地小 proof pool，特别包括 9 对、8 对和 7 对二元 target 的族，
另做 100,000,000 次评分，最好为 82/96。预算耗尽不是无解证明。

- 首轮日志 SHA-256：`f69a728edefb08822807633019db4d471b64c1b215f11f601d545dccf6a9a6ef`
- 首轮独立评分审计：`inventory-v3/heuristic-audit-v1.json`
- 小 proof pool 日志 SHA-256：
  `5ea0e688272d0fd16a73e13bb4568f78143ed36cb8ecf68c1d787a72360a8f18`

本轮没有得到正面构造，因此没有需要发布的 transported defense。若以后出现
96/96 候选，验证路径已经实现：重新重放完整来源 defense；用完整 permutation
建立 component wrapper 并再次通过普通 `verify_defense`；最后逐条重建和核对
96 条 rooted G7 覆盖。86 个 SMT timeout 和启发式未命中都保留为未决。

所有计算都在本机进行，没有访问远程服务器。未删除或改写任何既有证书。
