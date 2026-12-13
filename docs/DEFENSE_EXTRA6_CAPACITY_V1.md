# 六个新构件在既有 212 个实际块中的容量

2026-09-06，完整审计通过。固定顺序为运输 A、运输 B、g0k0、g0k1、g1k0、g1k1，对应新增库索引 11020–11025。48 个既有几何共 212 个实际块，全部 1,272 份真实七线覆盖集合经两个算法逐项核对相同，没有在其他已列嵌入下超过 96 的构件。

| 构件 | 212 块中最高容量 | 一个达到最高值的实际块 | 水平、竖直、正斜、反斜 |
| --- | ---: | --- | --- |
| transport-a | 75 | geometry 0 / kind 0 | 17、20、17、21 |
| transport-b | 75 | geometry 0 / kind 1 | 17、20、21、17 |
| g0k0 | 65 | geometry 0 / kind 0 | 7、6、36、16 |
| g0k1 | 77 | geometry 0 / kind 1 | 18、17、6、36 |
| g1k0 | 81 | geometry 0 / kind 0 | 22、12、30、17 |
| g1k1 | 66 | geometry 0 / kind 1 | 8、35、11、12 |

这里的容量是一个实际块能保护的不同真实七线数：只要某个已声明目标包含于交集便保护该线，同一线的多个目标不重复计数。先由完整包围盒枚举全部实际七线交集，再与逐目标区间算法计算的完整集合比较；同时逐标签核对 tiling 的 `locate/unlocate`，并与原 catalog 的每条真实线及交集 mask 相等。镜像块可能交换两个斜向计数。

六份完整普通证书的文件 SHA、整个 certificate 的 semantic SHA、原完整终审报告字节、目标集合均重新关联。两份运输还核对完整子证书、24 标签双射及此前全新 components 重放报告；四份新原生构件用 `source_identity` 绑定实际 rational release、pool 和报告。此次没有重复大博弈证明重放。

这些精确计数只覆盖六个当前目标族和既有 212 个带标签块，不排除其他标签双射、新安全目标族或其他形状，也不构成全局覆盖下界。两个 24 格连通的新原生族 g0k1、g1k0 已另立有界 raw 标签重排任务；本审计保留原标签与输入。

可复核产物：

- 程序：[audit_extra6_capacities.py](../tools/audit_extra6_capacities.py)。运行时原文也保留在结果目录 `source.py`。
- 完整 1,272 份实际线集合：[audit.json.gz](../certificates/defense-extra6-capacity-v1/completed-v1/audit.json.gz)，SHA256 `826298c887b32a079338b49f4c278f05c42f8eb4ab51142ef2e322c9c013915b`。
- 全部达到最高值的实际块：[summary.json](../certificates/defense-extra6-capacity-v1/completed-v1/summary.json)，SHA256 `d3c5225282edf8ef92500fa0678dbafb91a79ef695c23faf9cbeb4fd41a83b16`。
- 六源输入 `extra6.json.gz`，SHA256 `5a0d23e04cb394f411ed10c058ff982fe0825d5e478106dd46c5f432d72ebea9`。
- 原 212 块 catalog，SHA256 `177b0ed98e197d0fdc5352a91465cbeb0ef40f6c3235704d8ccf1da6042c4245`。
