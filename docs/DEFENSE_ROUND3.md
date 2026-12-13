# 第三轮：加深十六格局部结构搜索

日期：2026-09-05。规则仍为 `rules-v1`；目标是继续检查第二轮留下的 56 个十六格模板，未改变无限棋盘、每回合一子和四方向胜线的定义。

## 结果

**56 个模板全部得到排除结论；没有找到七子后手不败的构造。** 每个排除都由完整的局部攻击证书及覆盖约束不可满足性支持，不再是上一轮的预算不足。

- 本轮：56 个未决十六格模板全部转为确定排除，未留下新的十六格 unknown。
- 加上此前已排除的 14 个，本次模板族中检查过的 70 个十六格配置全部被排除。
- 累计仍是原来的 1,941 个不同参数配置；确定排除从 603 增至 659，未判定从 1,338 降至 1,282。复查和加深搜索没有被重复计算成新增模板。
- 下一批最小的未决局部游戏为 18 格，共 388 个配置。

这只排除声明的铺法、块类型周期和块内回应方式，不排除其他十六格形状，更不证明无限七子棋先手必胜。

深搜先完成 44 项，再通过断点续跑完成剩余 12 项；累计批次时间约 729 秒，包括求解、证书生成与检查。21 项相关测试通过，C++ 编译无警告，Python 检查通过。

## 范围与方法

输入来自 `certificates/defense-round2/aggregate.json` 的 `unknown_templates`，只选择面积为 16 的条目，共 56 项。实验摘要保存了这份输入的 SHA-256 和完整条目快照。已排除的模板不重复搜索。

每个模板的块形、周期和块类型均保持原样。本轮提高的是局部游戏的精确求解能力，不是把棋盘裁成 16 格后判断胜负。Z3 仍枚举整个平移周期内的七连线覆盖约束，局部 Maker-Breaker 游戏仍检查所有对方回复。

新增 `tools/local_game.cpp` 和 `src/connectplay/block_native.py`，替换较慢的 Python 局部搜索。实现使用整数位集、精确状态键和记忆化 AND/OR 搜索。威胁检查只处理立即获胜与必须回应的情况；其他分支没有深度截断，落子排序只影响运行速度。

搜索层通过 `game_factory` 接口接入原有结构合成流程；原 Python 求解器仍可使用。局部攻击或防守证书必须由原来的 Python 集合运算检查器独立重放，之后才允许产生排除或成功结论。

每次本地请求最多 5,000,000 个新状态；每个模板最多 100 轮候选修正。C++ 请求另有 120 秒超时。达到任一限制都返回未判定，不当作后手可守或不可守。未判定记录会保留尚未解决的目标组合，方便继续追查。

## 从反例提炼的筛选规则

首个十六格模板的局部攻击核心中，出现了三个目标的简单冲突。例如局部编号对应的目标为 `{6,7}`、`{8,13}`、`{7,10,13}`。

可以把它写成不依赖块形的规则：对于五个互不相同的点 a、a'、b、b'、c，后手不能同时保护 `{a,a'}`、`{b,b'}`、`{a,b,c}`。

证明只有几个落子：黑先占 a；白必须占 a'，否则黑下一手完成第一对。接着黑占 b，此时同时威胁 b' 和 c。白无论如何选择，黑的下一手都能完成第二对或三格目标。白选择局部其他空点，也不能化解这个威胁。

这里的“完成目标”指局部 Maker-Breaker 目标，不是无限七子棋的全局获胜。这个规则是安全条件之间不相容的局部证明。

加入 `--triple-forks` 后，覆盖求解器可直接禁止这种三目标组合。开启这个规则、不运行局部搜索（`--max-rounds 0`）的对照扫描，在 56 个模板中直接排除了 11 个；其余 45 个只是通过该必要条件，仍未判定。该规则经过六格棋盘上 720 种编号安排的无剪枝局部求解交叉检查，也保留了八子正向对照。

完整深搜与该规则对照覆盖的是同一批 56 个模板，结果不能相加。深搜保留原有覆盖条件；对照单独启用新规则，以区分具体证书带来的排除与可以直接推广的局部障碍。

对照记录位于 `certificates/defense-round3/frontier16-forks`。为兼容原有结果标签，它仍使用 `excluded_pair_constraints`，但记录中的 `triple_forks: true` 明确表示额外启用了上述规则。核验器会按照每条记录的开关重建对应的约束，不会把新规则悄悄加到旧实验中。

## 验证

新增的 C++ 核心通过以下交叉检查：

- 完整枚举四格棋盘上所有由双格、三格目标组成的 1,024 个目标集合，与原 Python 精确求解器比较，并逐一重放证书。
- 使用固定随机种子构造 36 个六格、八格、十格局部目标集合，比较博弈结果并重放证书。这些随机局部测试不是无限棋盘胜率实验。
- 八子正向对照成功；需要多轮局部攻击反例的七子负向对照也通过。
- 检查零预算返回未判定，测试构建启用未定义行为检查；编译使用 `-Wall -Wextra -Werror`。
- 检查未决模板输入快照和父文件摘要，防止实际续搜集合与声明不一致。

独立证书复查不调用 C++ 搜索程序，也不调用 Python 局部博弈搜索。排除结论仍依赖 Z3 不可满足性检查、整数几何代码，以及局部到全局的组合论证，并非 Lean 内核证明。

## 输出与复现

输出目录：`certificates/defense-round3/frontier16`。`summary.json` 保存模板快照、预算、完成情况、编译程序和源文件摘要；`results.jsonl` 或无损压缩的 `results.jsonl.gz` 保存逐模板结果与完整证书。读取、核验和断点续跑工具均支持这两种格式；大证书归档采用 gzip，压缩不改变证明内容。八子正向对照单独位于 `certificates/defense-round3/control`，不会计入七子成功数。

```sh
g++ -O3 -std=c++20 -Wall -Wextra -Werror tools/local_game.cpp -o /tmp/connectplay-local-game
.venv/bin/python tools/search_blocks.py --frontier certificates/defense-round2/aggregate.json --area 16 --native /tmp/connectplay-local-game --output certificates/defense-round3/frontier16 --verify --max-states 5000000 --max-rounds 100 --seconds 600
.venv/bin/python tools/search_blocks.py --frontier certificates/defense-round2/aggregate.json --area 16 --native /tmp/connectplay-local-game --output certificates/defense-round3/frontier16 --verify --max-states 5000000 --max-rounds 100 --seconds 600 --resume
.venv/bin/python tools/verify_blocks.py certificates/defense-round3/frontier16 --parent certificates/defense-round2/aggregate.json
.venv/bin/python tools/search_blocks.py --frontier certificates/defense-round2/aggregate.json --area 16 --triple-forks --output certificates/defense-round3/frontier16-forks --verify --max-rounds 0 --seconds 300
.venv/bin/python tools/verify_blocks.py certificates/defense-round3/frontier16-forks --parent certificates/defense-round2/aggregate.json
.venv/bin/python tools/summarize_blocks.py certificates/defense-round3 --parent certificates/defense-round2/aggregate.json
.venv/bin/pytest -q tests/test_block_native.py tests/test_block_search.py tests/test_block_records.py tests/test_defense.py
```

若批次时间预算到期但仍有未处理模板，使用同一命令加 `--resume` 继续；它保留已处理条目。复现实验可改用新的输出目录，以保留本轮原始记录。`completed` 表示模板列表是否全部经过处理，与各模板是否得到确定结论是两回事。

编译器或构建参数变化会改变二进制摘要；因此已有本地批次的原地续跑要求使用相同二进制。重新编译后的实验可使用新输出目录。当前源文件构建的二进制只负责寻找结果，任何新证书仍须独立复查。

累计结果和更新后的未决模板清单位于 `certificates/defense-round3/aggregate.json`，保留了第二轮父文件摘要及原始批次位置。下一轮应从这里选择未决模板，先应用三目标冲突规则过滤 18 格配置，再对剩余项进行局部精确搜索；无需重跑已排除的十二格、十六格配置。
