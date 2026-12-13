# 两个新连通构件的 raw 标签重排

2026-09-06 08:24 北京时间，新 g0k1、g1k0 两个完整连通的 24 格已证目标族各做四个独立随机种子，共八项。每项达到 100,000,000 次候选评估，均未找到容量 97；两来源的四次最好容量分别都是 77、81。这是有限启发式结果，不是全部标签双射的排除或容量上界。

每条不同的真实七线权重均为 1。两个实际 kind 的交集 mask 重数谱经标签映射 `i → (i + 12) mod 24` 后完全相同，每个 kind 都保留全部 198 条实际线。因此 raw 目标的全部标签双射搜索等价，正式八项使用 kind 0；两个 kind 的 12 组完整原生返回值控制仍全部检查。这里不声称方向或非均匀权重也等价。

来源沿两份原生 rational release、完整普通 pool、原完整终审报告的实际字节与整个 certificate semantic SHA 准入，没有改写成旧来源。两份原证书分别已有 142,279、120,508 个防守状态终审，此次不重复求解大博弈。最终新标签候选以精确双射和逆映射继承来源策略，真实覆盖再独立核对。

守护于 08:24:03 在 amax77 的 `/home/amax/xzq/connectplay-raw-connected-capacity-v1-20260906` 启动。监督 PID 238415，start ticks 135187945；计算 session 238416。CPU 40–43 启动时实测空闲，nice 19，每进程虚拟内存上限 32 GiB，空余内存底线 64 GiB、磁盘 8 GiB。总硬限 600 秒，对应最晚 08:34:03，任务实际 36.264 秒正常退出，exit 0、remaining members 0。回收时独立检查无存活自有会话。

本机冷审重新绑定全部源和输入，核验 24 个正式原生 proposal、12 个控制；第三种直接包围盒枚举得到的完整实际线集合均相同。84 个远端文件逐文件 SHA 核齐，原件全部保留。本批没有生成容量 97 的候选证书。

产物在 [deployment-v1](../certificates/defense-raw-connected-capacity-v1/deployment-v1)：

- [final-audit.json](../certificates/defense-raw-connected-capacity-v1/deployment-v1/final-audit.json)：`5fac899fd740f6d4d72ee07b6c544f9c7d80ba9f837988936444cf8a6dbc2eca`。
- 完整终态归档 `terminal-evidence.tar.gz`，5,290,842 字节：`c88a7e296c1f802b0ad19cd753a426fa3b6225dd486ed6fe291ec777ff8c0120`。
- 冻结 38 文件源码包 `source.tar.gz`：`a2d16060fa4d4786ee5d09acba87c48439cd06f31a27051dba31369c8e853f05`。
- `source-manifest.json`：`bfcecaabc9d09473b90120949a90fe90d4ad8e4be9a3f71b2b945753c9783c9f`。
- 八项 `matrix.json`：`fcdbbde96fb37f1736aa31e26a106a7f9835ee35af35d3efbe6c07f9dfbf5359`。

新准备器和运行器为 [prepare_raw_connected_capacity.py](../tools/prepare_raw_connected_capacity.py)、[run_raw_connected_capacity_batch.py](../tools/run_raw_connected_capacity_batch.py)。原已验证 raw 模型及旧批次不变；整个新批次未使用 uv、安装或删除命令。
