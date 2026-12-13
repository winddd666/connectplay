# 策略库重组：恢复点

截至 2026-09-06 01:02 北京时间，纯 Python、torch CPU、A800 CUDA 和 RTX4090 CUDA
路径均已完成各自验收。两张 GPU 各通过 28 组完整差分、256 次重启正控和独立核验，
覆盖均为 176/192。amax78 A800 的验收产物在 `certificates/defense-policy-cuda-v1/downloaded/`；
77 的两次验收及正式批见 [DEFENSE_POLICY_CUDA_CAMPAIGN_V1.md](DEFENSE_POLICY_CUDA_CAMPAIGN_V1.md)。

77 正式批的实际去重库为 163 策略；完成 30/192 项后，守护器检测到同卡外来进程，
主动停止本任务让位。30 项均保持 11/12；尚需收尾独立核验和剩余 162 项，不能视为有限库最优性证明。
全部已停验收和正式批均确认登记会话无遗留，没有删除任何产物。下面的 CPU 就绪记录保留为历史阶段证据。

## 当前文件

- `src/connectplay/policy_recombine.py`：按真实目标包含关系生成每个块类型、策略、
  胜线的精确位集；纯 Python 坐标搜索参考；惰性加载的 torch 批量坐标搜索；
  随机重启、时间预算和逐批进度回调；最终 `checked_partial`。
- `tools/search_policy_recombine.py`：加载和独立验证策略库、几何及已有下界；
  周期扩展；保存共享完整证书库、来源哈希、候选策略索引和覆盖；
  独立 `--verify` 模式。检查点为递增的新文件，保留历史。
- `tests/test_policy_recombine.py`：位集评分与独立物理胜线枚举相符、CPU 单调性、
  证书/覆盖篡改拒绝、CLI 产物与独立核验、待运行的 torch CPU 差分测试。
- `certificates/defense-policy-recombine-v1/`：冻结源码、CPU 正对照完整产物、
  初始 `readiness.json` 与更新的 `readiness-v2.json` 状态及哈希清单。

本地测试为 **4 passed、1 skipped，0.63 秒**，Ruff 与 diff 检查通过。唯一跳过项是
torch CPU 与 Python 对照，因为本地项目 venv 没有 torch。真实旧库正对照使用
11 个去重后的已证策略，`horizontal-phase0` 的 32 个重启保持 **176/192** 覆盖，最终
`verify_partial` 和独立 CLI `--verify` 都通过。这只是一个正对照。

## 真实 torch CPU 就绪检查已完成

amax78 独立目录 `/home/amax/xzq/connectplay-policy-readiness-20260905` 的任务使用
已有 Python 3.12.13 / torch 2.10.0+cu128。26 组差分包括原先跳过的随机用例、
稀疏/稠密位集、字节边界和全零平局，完整返回值全部与纯 Python 参考相等。
随后两个 backend 的旧库正对照都完成 32 次重启、4 批，取得相同的策略选择
`[10, 10]` 和 **176/192** 覆盖；两次独立 CLI `--verify` 均通过。

旧文档所写的“14 个策略”已按实际配置更正：输入库有 13 份证书、10 个不同的
目标集合，加上该几何的基线后，CLI 实际采用 11 个不同策略；原本保存的
`cpu-control/config.json` 同样记录 11。此次没有修改搜索实现。
这里的 11 仅指该 CLI 按目标集合去重后的正控库；旧 `compose_joint_frontier`
实验的 `audit.json` 按当时口径记录 14，两者不可混用，历史实验记录保持原样。

监督器记录启动和退出，115 秒开始停止、总预算 120 秒；任务在 **9.108 秒**
正常完成。整棵进程树固定在一个实测空闲 CPU（逻辑 CPU 2）、nice 19，torch
计算和 interop 线程均为 1。`CUDA_VISIBLE_DEVICES` 为空且整个检查中 CUDA
未初始化。所有输出、缓存和临时目录都在上述新目录，监督器与子任务会话的
活动进程数在退出后均为零。运行时动态保留 64 GiB 可用内存和 8 GiB 磁盘。

完整结果已下载到
`certificates/defense-policy-recombine-v1/torch-cpu-readiness/downloaded/`，40 个
产物逐个核对 SHA256；其中 `results/acceptance.json`、`results/differential.json`、
`lifecycle.jsonl` 和 `exit.json` 保存验收及退出证据。冻结源包
`remote-source-v2.tar.gz` SHA256 为
`ad454b0f89986eee351d0fdfac1c1291b034548d9c593bcb5d85993414c9435c`；
结果包 `readiness-results.tar.gz` SHA256 为
`e353fc166e093ffcc8b5797b2d8eda85071aa2e5dbebb557ad9dcc8485341c9e`。
较早的 `remote-source.tar.gz` 仅是未部署草稿，保留归档。

## 算法边界

每个周期块类型恰选一个已证局部策略。覆盖位集的第 `l` 位表示：该策略至少有
一个已保护目标包含于第 `l` 条胜线在该类型某个实际块中的交集。
整个选择的覆盖是各类型位集的并集。

torch 对某一类型的全部策略并行计算增益，以批量随机重启和坐标更新提出新的
策略索引。每批分数先经过精确整数位集复核，最终重新构造局部证书并用
`line_report` 与 `verify_partial` 重放。GPU 不承担胜负判定或最优性证明。
无改进、时间耗尽和坐标局部最优都不能解释为全局最优。

库的完整证书只在 `library.json.gz` 保存一份；每个 `case-*.json` 通过哈希和
策略索引引用它。独立 `--verify` 会重新读取共享证书库并重建每个完整部分防守。

## 恢复后按这个顺序推进

已找到的服务器环境是 amax78：
`/home/amax/xzq/connectplay-policy-value-v0/.venv/bin/python`，Python 3.12.13，
torch 2.10.0+cu128。此前用户指定的物理 GPU 2 是 A800 80GB；恢复时仍须检查它
是否空闲，并遵守父 agent 的资源与截止时间守护。CPU 验收没有触碰该 GPU。

1. CPU 差分与旧库正控均已完成，详见 `readiness-v2.json`，无需重复这两步。
2. 下一项是仅在明确空闲且获得授权的 GPU 上运行短批，保持外部时间/资源守护
   和检查点；CUDA 张量执行与 GPU 性能仍待验证。
3. 加入 130 个静态策略和 15 个真合作策略，对 48 种几何及更多周期尝试重组。

最小 CPU 正对照命令（在项目根目录）：

```sh
.venv/bin/python tools/search_policy_recombine.py \
  --geometries certificates/defense-joint-v2/geometries/parents.json \
  --library certificates/defense-joint-v2/recombined/new-library.json.gz \
  --output /tmp/policy-recombine-next-cpu \
  --geometry-limit 1 --restarts 32 --batch-size 8 --sweeps 2 \
  --seconds 2 --wall-seconds 60 --backend python --device cpu
```

真实 torch CPU 检查将 Python 可执行文件替换成对应环境，并将 backend 设为
`torch`，保持 `--device cpu`。所有服务器输出目录必须换为 `/home/amax/xzq/`
下面的新目录。该工具不自动选择或扫描 GPU。

```sh
.venv/bin/python tools/search_policy_recombine.py --verify /tmp/policy-recombine-next-cpu
```

最新策略库来源：

- `certificates/defense-joint-v2/structure/double-gap-static-library.json.gz`：
  130 份静态组件策略，SHA256
  `749de479b21bc8ffa39bbd4eede2e664f49d494c01e1f3b25d885392f33f18fa`。
- `certificates/defense-joint-v2/structure/cooperative-library.json.gz`：
  15 份真合作 DAG 策略，SHA256
  `2f20258a822ab72d44140814472f9cc40ae52907996ec3b93aabb37fcc830b4a`。

可多次传 `--library` 合并来源。`--periods 1x1 2x1 1x2 2x2` 允许更多周期中的块
类型分别选策略；默认只做 `1x1`。`--seconds` 是每个几何搜索预算，
`--wall-seconds` 在配置/批次之间检查整个运行预算。初始库重放、单批张量调用和
最终证书检查期间不作硬中断，因而**仍需要外部截止时间守护**。检查点保存最佳
候选，但目前没有自动恢复随机数状态的入口；可以据完整库、索引与 seed 复查或
重新开始短批。

恢复仍须遵守用户最后授权：只用 amax77/amax78 空闲资源，给原有任务留足资源；
北京时间 2026-09-06 09:00 前结束研究计算；远端工作只在 xzq；不执行删除或清理。
