# 提交基线 2026-09-14：把十轮防守研究纳入 Git

2026-09-14。规则仍为 `rules-v1`：无限整数棋盘、双方每回合一子、四方向、长连获胜。
本文只记录**提交口径**——纳入了什么、排除了什么、判据是什么、怎么验收；
研究结论本身见 [`DEFENSE_RULE_EXTRACTION_V1.md`](DEFENSE_RULE_EXTRACTION_V1.md)，
方向入口见仓库根目录的 `搜索方向.md`。

## 结论先说

**本次把 1,169 个文件 / 21.40 MB 纳入 Git，同时用 `.gitignore` 挡下 `certificates/` 下的
827 条 / 31 GB 运行证据。这是十轮防守研究第一次进入版本控制。**

在此之前 `main` 停在 `55c5911`，只有 7 个 commit、`.git` 2.2 MB、已跟踪文件 58 个，
而工作区里躺着 30.84 GB / 213,399 个未跟踪文件。`docs/STATUS_2026-09-05.md` 第 9 行
已经承认过后果："不能仅靠当前 SHA 重现这些实验"。本文是该文档「下一步队列」第 1 条
（"整理可复现基线"）的落实记录。

## 一、纳入了什么

| 顶层 | 文件数 | 体积 | 内容 |
| --- | --- | --- | --- |
| `tools/` | 509 | 4.27 MB | 求解器、检查器、审计与部署工具 |
| `certificates/` | 391 | 15.21 MB | 每轮的**第一层结论文件**（见第四节） |
| `docs/` | 128 | 0.98 MB | 十轮报告、状态文档、方向文档、导向页 |
| `tests/` | 77 | 0.34 MB | 回归与验收测试 |
| `src/` | 62 | 0.56 MB | 引擎与 Web 层 |
| `scripts/` | 1 | 0.01 MB | `scripts/check_staged_blobs.py`（本次新增，见第五节） |
| 仓库根 | 1 | 0.03 MB | `搜索方向.md` |
| **合计** | **1,169** | **21.40 MB** | |

外加四个**已跟踪**文件的改动：`.gitignore`（见第四节）、`pyproject.toml`、
`uv.lock`（见第三节）、`docs/NEXT_DEPLOYMENT.md`。

## 二、排除了什么，判据是什么

`certificates/` 下共 145 个目录、213,399 个文件、**31 GB**，89 个单文件超过 50 MB，
最大单个 934 MB（`certificates/defense-joint-v2/coverage144-terminal-v1/tail-attempt3.tar.gz`）。
这些是运行证据，不是源码，不进入版本控制。

**判据的确定过程（关键：按体积排除是不够的）**：

| 尝试的规则 | 剩余规模 | 结论 |
| --- | --- | --- |
| 只取文本类小文件（<100 KB 的 md/json/txt/log/py/cpp/h） | 93,224 文件 / 448 MB | 不可行 |
| 只取"结论性命名"（manifest/index/README/summary/audit/verify） | 29,161 文件 / 51 MB | 不可行 |
| `certificates/<轮>/<file>`（目录第一层）全部 | 668 文件 / **1,254 MB** | 仍不可行 |
| 第一层 + 单文件 < 1 MiB | 619 文件 / 30.7 MB | **可行，本次采用** |

失败的原因在于**每一轮都在每个 case 子目录里生成了自己的 `verification.json`**，
所以"命名像结论"的文件有 29,161 个。真正把结论层与运行层分开的是**目录深度**：
轮次目录的第一层是结论，第二层往下是这一轮跑出来的证据。

第一层里仍有 49 个 ≥1 MiB 的文件，独占 1,223 MB，集中在 `*.tar.gz`（41 个 / 1,100 MB）、
少数巨型 JSON（`window-scope.json` 16 MB、`capacity-target-universes.json` 10 MB、
`matrix.json` 7 MB）和 6 个无扩展名的编译产物（`*-static` / `*-native`，各约 2.4 MB）。
它们按名字逐条排除——因为 `.gitignore` 不能按体积过滤。

## 三、`uv.lock` 的镜像污染

`~/.config/uv/uv.toml` 把默认索引设成了清华镜像，导致 `uv.lock` 的一次改动里
混进了 416 条 URL 重写（`pypi.org` / `files.pythonhosted.org` → `pypi.tuna.tsinghua.edu.cn`），
与真正需要的 z3-solver 新增混在一起。两侧形态是可确定的：

| | `HEAD:uv.lock` | 修复前 | 修复后 |
| --- | --- | --- | --- |
| 包文件 URL | 378 × `files.pythonhosted.org/packages` | 386 × `tuna/packages` | 386 × `files.pythonhosted.org/packages` |
| 索引 URL | 29 × `pypi.org/simple` | 30 × `tuna/simple` | 30 × `pypi.org/simple` |

差值 8+1 正好是 z3-solver 新增的 wheel 与索引行；`/packages/...` 之后的路径**逐字节相同**，
全部 sha256 未变。因此不需要联网重锁，用两条锚定各自路径前缀的替换即可确定性还原：

```sh
sed -i -e 's|https://pypi.tuna.tsinghua.edu.cn/packages|https://files.pythonhosted.org/packages|g' \
       -e 's|https://pypi.tuna.tsinghua.edu.cn/simple|https://pypi.org/simple|g' uv.lock
```

还原后 `git diff uv.lock` 只剩 **20 增 1 删**：`research` extra 声明、z3-solver 的
specifier 行、`provides-extras = ["dev", "web", "research"]`，以及 `z3-solver 4.16.0.0`
的包块（1 个 sdist + 8 个 wheel）。若将来 sed 后仍有多余差异，再改用配置文件注释里
写明的逃生口 `UV_DEFAULT_INDEX=https://pypi.org/simple uv lock`。

## 四、`.gitignore` 白名单的确切语义

在 `.gitignore` 末尾追加一段，现有 25 条不动。核心是**默认全排除 + 逐层放行**：

```gitignore
/certificates/**                    # 默认：certificates 下一切忽略
!/certificates/g4-v2.txt            # 已跟踪文件保持可跟踪
!/certificates/*-release-index.json # 直属 certificates/ 的跨目录发布索引
!/certificates/*/                   # 放行轮次目录本身
!/certificates/*/*.md               # 放行第一层的结论文件（按扩展名）
!/certificates/*/*.json
...                                 # txt / html / json.gz / pdf / png
/certificates/*/*.tar.gz            # 第一层里仍属证据的，按名字排除
/certificates/*/window-scope.json
...                                 # 巨型 JSON 与编译产物
```

三条容易看错的语义，写在这里以便将来维护：

1. **为什么必须先放行目录**：git 的规则是"父目录被排除时，子文件无法被重新包含"。
   所以 `!/certificates/*/` 是 `!/certificates/*/*.json` 能生效的前提。
2. **深度 3 及以下为什么保持忽略**：没有任何规则去重包含它们。`*` 不跨 `/`，
   所以 `!/certificates/*/*.json` 匹配不到 `certificates/<轮>/<子目录>/x.json`。
   这正是挡住 21 万文件的那块板。
3. **性能是设计的一部分**：由于第二层的子目录整体落在 `/certificates/**` 里，
   git 不会下降进去，所以 `git status` 只 stat 到 668 个第一层文件，
   而不会遍历 213,399 个文件。

`git check-ignore` 可以在改动后立刻自检。**只有不带 `-v` 时它才是布尔判据**：
被忽略则打印路径并退出 0，未被忽略则无输出并退出 1。

```sh
git check-ignore certificates/g4-v1.txt                                     # 有输出，退出 0
git check-ignore certificates/defense-rule-extraction-v1/dg37-rule.json.gz  # 无输出，退出 1
```

加 `-v` 会打印**起决定作用的那条规则**，而否定规则以 `!` 开头——所以放行的路径在
`-v` 下**同样有一行输出**，且两种情况的退出码都是 0。那行的 `!` 才是"未被忽略"的标志：

```sh
git check-ignore -v certificates/g4-v1.txt
#   .gitignore:36:/certificates/**                certificates/g4-v1.txt
git check-ignore -v certificates/defense-rule-extraction-v1/dg37-rule.json.gz
#   .gitignore:45:!/certificates/*/*.json.gz      certificates/defense-rule-extraction-v1/dg37-rule.json.gz
```

## 五、暂存门禁

`.gitignore` 只能按路径过滤，挡不住"某个第一层文件将来长到 200 MB"。因此新增
`scripts/check_staged_blobs.py` 作为体积这一半的策略：提交前运行，它读索引里每个 blob
的体积，超限则非零退出。

| 限制 | 值 |
| --- | --- |
| `certificates/` 下单文件 | 1 MiB |
| 其他位置单文件 | 4 MiB |
| 已暂存总量 | 40 MiB |
| 禁止路径 | `certificates/g4-v1.txt` |

```sh
.venv/bin/python scripts/check_staged_blobs.py            # 检查索引
.venv/bin/python scripts/check_staged_blobs.py <路径>...   # 检查指定路径（未暂存时取工作区体积）
```

对本次的 1,169 个文件实测：`1169 blobs, 21.40 MB`，全部在限内。故意传入
`certificates/defense-target-export-v1/final-artifacts.tar.gz`（820.8 MB）时会以
非零退出并报 `OVER ... 820.8x`。

## 六、保留材料

- **`certificates/g4-v1.txt`（2,272,314 B，2026-07-31）未跟踪，本次不纳入。**
  它落在 `/certificates/**` 的默认排除里，所以从此**结构上不可能被顺手提交**，
  不再依赖每次人工检查；门禁里也额外把它列为禁止路径，双保险。
- **`certificates/g4-v2.txt` 是 `certificates/` 下唯一已跟踪的文件**，
  `.gitignore` 只影响未跟踪文件，它的跟踪状态不受本次影响。
- **G5 暂存建议**：仓库 `docs/` 下**并不存在** `G5_G6_RECOMMENDATIONS.md`；
  唯一一份在 `artifacts/worktrees/g5/docs/`，而 `artifacts/` 被 `.gitignore` 忽略。
  因此它结构上扫不进本次提交，无需额外处理。

## 七、提交边界

分四个 commit，沿用仓库既有风格 `<type>: <imperative lowercase summary>`，
无 body（`main` 上 7 个、全仓 94 个 commit 全部如此）。

| # | 范围 | 消息 |
| --- | --- | --- |
| 1 | `src/`、`tools/`、`tests/`、`scripts/` | `feat: add the defense research solver and tooling` |
| 2 | `docs/*.md`、`docs/ORIENTATION_7_IN_A_ROW.html`、`搜索方向.md` | `docs: archive the ten-round G7 defense research` |
| 3 | `.gitignore`、`certificates/` 结论层、本文 | `docs: track the per-round certificate conclusion layer` |
| 4 | `pyproject.toml`、`uv.lock` | `chore: sync the research extra and normalize the lockfile` |

## 八、验收步骤

```sh
# 1. 忽略规则：保留材料必须被挡、本轮证书必须放行（不带 -v 才是布尔判据）
git check-ignore certificates/g4-v1.txt                                 # 有输出，退出 0
git check-ignore certificates/defense-rule-extraction-v1/dg37-rule.json.gz  # 无输出，退出 1

# 2. 规模复核
git ls-files --others --exclude-standard | wc -l   # 1,169
git ls-files certificates/ | wc -l                 # 修复前 1，入库后 391

# 3. 门禁（每个 commit 前）
.venv/bin/python scripts/check_staged_blobs.py

# 4. 锁文件
grep -c 'tuna.tsinghua' uv.lock                    # 必须为 0

# 5. 本轮证书与文档记录的指纹一致
git show :certificates/defense-rule-extraction-v1/dg37-rule.json.gz | sha256sum
#   应为 a21c37c83e07943a9977e5889f018c4e0c113c2e37c598b85251dc08850413ef

# 6. 工程入口（照 docs/STATUS_2026-09-05.md 的既有检查；数字为 2026-09-14 实测）
ruff check src tests scripts
.venv/bin/python -m pytest -q     # 570 通过、3 跳过（scipy ×2、torch ×1 未安装）；直调 pytest 有路径问题
npm run build --prefix frontend   # 成功
lake build                        # 成功（12 jobs）
```

> 该文档第 53 行记录的「88 项全部通过」是 2026-09-05 06:30 的状态。测试规模此后增长到
> 570 项，其中一项曾在收集阶段失败，已在第十节修复。

## 九、验收第 5 步查出的问题：证书写入端不确定

按第 5 步从暂存区取本轮证书核对指纹时，`dg37-rule.json.gz` 实测 `5bc595f1…`，
而文档里记录的值是 `de31f52b…`——**15 个规则证书全部对不上**；
而来源证书、三个工具、以及全部 15 个文件的**字节数**偏偏都完全一致。

原因是写入端。`tools/residual_rule.py` 原先用
`gzip.open(path, "wb", compresslevel=9)` 落盘，而它会把**当前时间**写进 gzip 头的
MTIME 字段，并在输出名以 `.gz` 结尾时把**文件名**塞进 FNAME 字段。
头里这两个字段一变，压缩数据的字节数分毫不差、SHA-256 却完全不同——
后果是：**任何记录下来的 SHA-256 都不可能由规则本身重现**。
（gzip 头实测：规则证书 `FLG=8` + 真实 MTIME；来源证书 `FLG=0` + `MTIME=0`。）

修法是把这两个字段钉成常量，让字节只由内容决定：

```python
with open(path, "wb") as raw, gzip.GzipFile(
    filename="", mode="wb", fileobj=raw, compresslevel=9, mtime=0
) as handle:
    handle.write(json.dumps(payload, separators=(",", ":")).encode())
```

15 个证书据此重新生成。**决定性的一点是解压后的内容逐字节完全不变**，
所以此前所有 `verify` 结论原样沿用（15/15 `VERDICT OK`、`mismatch after table = 0`、
每行的规则精确数与例外数都与原表一致），变的只是容器：

| | 修复前 | 修复后 |
| --- | --- | --- |
| gzip 头 | `FLG=8`（含文件名）+ 真实 MTIME | `FLG=0` + `MTIME=0` |
| `dg37` 体积 | 46,050 B | 46,035 B（差的 15 B 正是 `dg37-rule.json` + 一个 NUL） |
| 15 个合计 | 665,309 B | 665,071 B |
| `dg37` 的 SHA-256 | `de31f52b…`（不可重现） | `a21c37c83e07943a9977e5889f018c4e0c113c2e37c598b85251dc08850413ef` |

确定性已实测：同一来源，在两个**不同输出路径**、两个**不同时刻**各生成一次，
两次输出与仓库内文件**三者哈希完全相同**。`tools/residual_rule.py` 因此也有新哈希
`3540b78b…`；`README.md`、`REPORT.html`、`DEFENSE_RULE_EXTRACTION_V1.md` 与
`STRATEGY.md` 里的体积、压缩比与指纹已同步更新为重新生成后的值。

## 十、验收第 6 步查出的问题：一个测试模块无法被收集

跑 `python -m pytest -q` 时收集阶段直接中断，0 项执行：

```
tests/test_pairing_column_generation.py:10: from tools.run_pairing_column_generation import ...
tools/run_pairing_column_generation.py:17: from check_policy_capacity_audit import protected_lines
E   ModuleNotFoundError: No module named 'check_policy_capacity_audit'
!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!
```

根因是那个工具第 17 行的**裸同级导入**。`from check_policy_capacity_audit import ...`
只在 `tools/` 本身位于 `sys.path` 时成立，也就是"在 `tools/` 下直接运行脚本"这一种调用方式；
而测试是把它当作 `tools.run_pairing_column_generation` 包导入的，此时该名字不可解析。

**这是既有缺陷，不是本次引入。** 时间线可以对上：
`tests/test_pairing_column_generation.py` 的 mtime 是 **2026-09-05 15:24**，
而记录「88 项全部通过」的 `docs/STATUS_2026-09-05.md` 写于同一天 **06:30**——早了约 9 小时。
此后测试规模从 88 涨到 570，这个模块始终没被成功收集过，也没有任何文档记录过。

**判据**：仓库里另外 23 个被测试以 `from tools.<X> import ...` 导入的工具
（`audit_small_cores`、`search_policy_recombine`、`guard_research_jobs` 等），
全部只导入 stdlib 与 `connectplay.*`，**没有一个导入同级模块**——
`run_pairing_column_generation.py` 是唯一的例外。修复即让它回到这条既有惯例。

**修法**（3 行，只加导入垫片，不碰任何计算）：

```python
try:
    from check_policy_capacity_audit import protected_lines
except ModuleNotFoundError:  # imported as tools.run_pairing_column_generation
    from tools.check_policy_capacity_audit import protected_lines
```

先试裸导入，保留原有的脚本调用方式；只有失败时才走包路径。
`tools/check_policy_capacity_audit.py` 自身只依赖 stdlib 与 `connectplay.*`，所以包路径可解析。

**验证**：两种导入方式都可用；该测试单跑 2 项通过；完整套件 570 通过、3 跳过；
`ruff check src tests scripts tools/run_pairing_column_generation.py` 通过
（该文件在既有的 `ruff` 范围之外，因为 `tools/` 整体不在第 6 步的检查范围内）。

## 范围与未证明的部分

- **本次只建立可复现基线，不把任何未冷审的结果升级为证明。**
  十轮排除结果仍然只限各自声明的铺法与独立块模型，不能外推到任意形状或无限棋盘；
  **G7 后置白方不败仍未解决**，本轮规则提取也没有改变这一点。
- 纳入的是**文本基线**，不是完整证据。结论层里的每个数字都能追到对应文档与
  SHA-256，但**重放这些结论需要 `certificates/` 下的运行证据，而那部分仍在本地**，
  只有 31 GB 的目录本身。也就是说：本次让"代码与报告"可复现，
  没有让"证据"可复现。
- 第一层里的 `.py`（68 个）、`.log`（56 个）、`.xml`（26 个）、`.stderr` / `.stdout`
  （共 14 个）等运行残留**没有纳入**。若将来判定其中某些是必要证据，
  需要在 `.gitignore` 里逐类放行，并确认单文件仍在门禁限内。
- `uv.lock` 的还原是**文本等价**操作，全部 sha256 未变；没有重新解析依赖树，
  因此没有引入版本漂移的风险，但也没有验证 z3-solver 在该锁下能实际安装成功。
