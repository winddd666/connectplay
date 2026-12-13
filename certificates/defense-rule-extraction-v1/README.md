# 规则证书 `residual-rule-v1`（15 个联合代表）

把 `residual-hypergraph-v1` 证书里逐状态的决策压成 **一条打分规则 + 一张例外表**。
dg37 一个代表是 346,853 条决策 → 1 条规则 + 8,404 条例外；**同一条规则不调参**，
在全部 15 个代表上各自复现各自的证书（合计 4,747,120 个状态、113,726 条例外、精确率 97.60%）。
读法见 [`STRATEGY.md`](STRATEGY.md)，完整报告见 [`REPORT.html`](REPORT.html)。

## 内容

每个代表一个文件，命名 `dg<编号>-rule.json.gz`；编号是 `defense-joint-v2` 的 double-gap 序号，
来源证书的路径记在文件自己的 `source_certificate` 与 `source_sha256` 字段里。

| 文件 | 白方状态 | 例外 | 规则精确 | SHA-256 |
| --- | ---: | ---: | ---: | --- |
| `dg37-rule.json.gz` | 346,853 | 8,404 | 97.58% | `a21c37c83e07943a9977e5889f018c4e0c113c2e37c598b85251dc08850413ef` |
| `dg617-rule.json.gz` | 206,824 | 3,156 | 98.47% | 体积 18,797 B |
| 其余 13 个 | — | — | 96.56%–98.24% | 见 `REPORT.html` 的完整表 |

`STRATEGY.md` 一页策略、`REPORT.html` 完整报告（含跨 15 个代表的对照表）。

来源证书：`certificates/defense-joint-v2/structure/cooperative-residual-proofs/question-00.json.gz`
（`e2d11adc5a8d99ee0b491deaa9ad9bdc3c9484d355b5f6524bd11cef779331a5`，1,939,016 B gz）。
规则证书 46,035 B gz，**小 42.1 倍**。

例外深度工具：`tools/exception_depth.cpp`
（源 `49325e8facaed88086a1324148328dd4d6474aa06f51f5fb83c64e1f32db76e1`，二进制
`fea831fcc75ff9cc771b3ef5481bca3a1c7f28f76eb488426e6068fd661da1e1`），
构建 `g++ -O3 -std=c++20 -Wall -Wextra -Werror -static -o /tmp/exception_depth tools/exception_depth.cpp`。

工具：`tools/residual_rule.py`
（`3540b78b192330fdd4def0a7086e0b2662e47ff793b6be306d8ce4b7918de8b8`）。两个子命令：

```
python tools/residual_rule.py extract <来源证书.json.gz> certificates/defense-rule-extraction-v1/dg37-rule.json.gz
python tools/residual_rule.py verify  <来源证书.json.gz> certificates/defense-rule-extraction-v1/dg37-rule.json.gz
```

15 个代表逐个跑同一对命令即可；来源证书的路径在
`certificates/defense-joint-v2/structure/cooperative-verified-index.json` 里按 double-gap 序号索引。

## 规则证书的格式

```json
{
  "format": "residual-rule-v1",
  "source_certificate": "...",
  "source_sha256": "...",
  "size": 24,
  "declared_targets": [18 个声明目标掩码],
  "rule": {"R1": "...", "R2": "...", "E": "...", "weight_shift": 3, "weight_base": 7},
  "white_states": 346853,
  "exceptions": [[空格数, [规范线族掩码...], 应手], ...]   // 8,404 条
}
```

规则作用在**残差状态**上：`(e, F)`，`F` 是尚未被白方封死的交叉线族，掩码是白方在这一步之前
对该族做的稠密重标号（与来源证书 `choices` 里的编码一致）。例外表的键是 `(e, 规范线族)`，
命中的状态直接取表里的应手，否则按 R1 排序、取 R2 的第一名。

## 验证记录

`verify` 走两遍，第一遍**只读规则和例外表**，不碰任何存储的应手：

```
stored decisions             346853
rule-reached decisions       346853
stored decisions missed      0
decisions that differ        0
black completions under rule 0
rule states outside stored   0
VERDICT OK
```

关键是最后一行。规则自己的走法**从没走到来源证书的状态集之外**，所以"逐条一致"才真的等于
"安全性从原证书转移过来"：既然规则在证书覆盖的每个状态上都照抄证书的应手，而证书状态集在这套走法下封闭，
规则就不可能碰到证书没证明过的局面。

第二遍用存储的应手重放，用于对照。两次重放对全部 346,853 个白方状态给出同一组决策。

## 独立交叉验证

例外集由两份互不相干的实现各算一遍，结果完全相同：

- `tools/residual_rule.py`（本目录证书的生成者）
- 会话中的探针脚本（按黑方走法枚举可达状态，再逐状态比对规则与证书）

两者都得到：346,853 个白方状态、8,404 条例外，且例外按规则排名分布相同
（第 2 名 5,865、第 3 名 1,746、第 4 名 233、第 5 名 281、第 6 名 64、第 7 名 134、
第 8 名 36、第 9 名 29、第 10 名 14、第 11 名 2；"弃权" 0 条）。

另有一条独立度量：把**所有**黑方走法产生的应手记录（含重复）都算上，共 758,629 条，
规则的排名第一格与存储应手相符 745,886 条（98.32%）；其中"不是活跃格"的 **0** 条。

## 例外表能压到多短

例外表存的是"这一格不安全"，而"不安全"可以当场算出来。用 `tools/exception_depth.cpp`
测每条例外需要多深才能被反驳（只查证书排在自己应手**之上**的格）：

| | 合计（15 个代表） | 占比 |
| --- | ---: | ---: |
| 浅层规则 == 证书 | 112,767 | **99.16%** |
| 可能不同 | 944 | 0.83% |
| 预算未决 | 0 | — |

所需层数上限**就是 8**：4 层 1.0%、6 层 70.3%、8 层 27.9%；逐代表一致率 96.87%–99.82%。
即 R2 的"取第一个安全格"可以读成"取第一个 6–8 层内反证不掉的格"。

但 **"8 层内没被反驳"不等于"安全"**——剩下 0.83% 必须保留，表不能被完全删掉。
这个结果说的是例外可以被一个浅搜索复现，不是规则的安全性可以被浅搜索证明。

## 边界

- 15 个代表都做了完整的 `extract` + `verify`（15/15 `VERDICT OK`），例外集的**并列结构**
  （`in_group == same_profile`、`diff == 0`、含 1 格线 0 例外）也已在 15 个代表上逐代表实测。
  但**"三层结构"的百分比表只在 `dg37` 上算过**，而 dg37 恰好是 15 个里最不典型的一个
  （并列例外占比 64.0%，其余 14 个是 73.3%–87.4%），那张表不能当成共同画像。
- 例外表是**规则的必要补丁**，不是可有可无的注释：去掉它贪心会被反证。
- 规则证书不替代来源证书，它是一次**表示方式的改写**。安全性论证来自"逐条一致 + 状态集封闭"，
  两个前提都在 `verify` 里被检查。
