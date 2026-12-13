# 联合覆盖的持续搜索接口

`tools/run_coverage_campaign.py` 将父证书、seed、周期乘数展开成独立 CPU 作业。父输入是 JSON 列表，每项为 `{"name": "name", "parent": "path/result.json.gz"}`，也接受路径字符串。父文件可以是旧联合修补结果或标准部分防守证书。

```sh
PYTHONPATH=src python tools/run_coverage_campaign.py \
  --parents certificates/defense-joint-v2/geometries/parents.json \
  --output NEW_OUTPUT \
  --native /path/to/local-residual \
  --oracle hybrid --seeds 0 1 2 --seconds 180 --workers 12 \
  --defense-source certificates/defense-joint-v2/structure/split-depth1-swaps0/component-frontier.json.gz
```

`--periods 1x1 2x1 1x2` 扩展周期并允许各副本使用独立局部策略；旧几何本身不变。`--attack-source` 可重复提供经过重放的攻击池或旧结果，`--defense-source` 可重复提供标准部分防守结果、组件前沿或策略池。局部格点编号和格子数相同的策略可跨物理几何复用；每份导入证明均由独立检查器重放。

作业保存 `config.json`、逐事件写入的 `events.jsonl`、每十五秒至多更新一次的 `checkpoint.json.gz`、最终 `result.json.gz` 和 `summary.json`。每个已核验攻击核在可选最小化前写入日志，避免后续预算耗尽丢失已有事实。输出目录必须是新目录。

续搜使用单任务工具：

```sh
PYTHONPATH=src python tools/search_joint_coverage.py PARENT NEW_OUTPUT \
  --native /path/to/local-residual --oracle hybrid \
  --resume PREVIOUS/result.json.gz --skip-unresolved --seed 7 --seconds 600
```

也可用 `--resume PREVIOUS/events.jsonl` 从事件恢复。只有末行尚未完整写入时允许忽略该行；其余格式错误会拒绝。`--revisit-unresolved` 重新尝试旧的未决局部问题；省略时跳过这些目标族的超集。每项未决记录保存完整 SAT 选择、当前局部目标、阶段、预算及候选哈希。

跳过只约束探索用的 solver，证明用的 solver 只包含可重放攻击。探索空间因跳过耗尽时状态为 `exploration_exhausted`，不能据此缩紧数学上界或声称不存在防守。最终检查器独立重建上界，不读取跳过约束。`unresolved_records` 统计历史记录，记录中的问题后来可能已被其他策略或攻击解决。

`max_states` 限制单次局部查询；`local_seconds` 限制该候选求解及最小化的时间窗口。证书重放和输出可能使作业实际墙钟时间超过搜索秒数。hybrid 的构造预筛耗时及其局部状态不计入底层 native 状态计数。

本次实现验证包含：未知候选全跳过仍不产生错误上界、恢复后重访并求得小棋盘精确最优、局部证据跨 kind 复用、证书阶段失败归档、最小化中断前保存攻击、候选哈希篡改拒绝、组件证书的身份/分区/计数篡改、事件恢复及扩周期。另有四个小棋盘 residual CLI/runner 端到端实验，全部独立核验。原十二配置、四个 seed、三个周期乘数、每任务六百秒的 144 作业计划仅已冻结，文件为 `certificates/defense-joint-v2/coverage-matrix-v1/plan/matrix.json`；是否实际运行以各批次结果为准。
