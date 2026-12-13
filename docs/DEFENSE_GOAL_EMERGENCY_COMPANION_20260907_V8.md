# 七子防守：额度耗尽后的恢复手册 V8

> V7 JSON 保留作失败记录，其中 finite-corner closure 的散列曾被手工误录；只使用本 V8 与 V8 JSON。

记录时间：2026-09-06 18:15 UTC 左右。授权硬截止为 2026-09-06 22:08 UTC，即北京时间 2026-09-07 06:08。

## 若 Codex 周额度先耗尽

服务器和本机的已启动计算不会依赖当前 Codex turn。不要重复启动同名任务。等额度恢复后，在本机运行：

```bash
codex resume --last -C /home/xzq/projects/connectplay --sandbox danger-full-access --ask-for-approval never
```

先读这三个文件：

1. `certificates/defense-goal-runtime-v1/autonomous-continuity-deployment-20260906-v8.json`
2. `certificates/defense-goal-runtime-v1/continuity-prefix-manifest-20260906T1815Z-v8.json`
3. `docs/DEFENSE_GOAL_RESULTS_20260906.md`

V8 前缀清单已经逐文件绑定当时完成的 369 个 full404 最小化检查点、68 个 full785 结果/审计/生命周期三件套，以及 paired cycle09 的关键产物。之后新增的文件不在该前缀中，应通过各任务自己的终态审计重新绑定。

## 会自行完成的关键链

- full404 主冷审：`certificates/defense-paired-safe-transport-v1/full-cold-audit-local-v3`
- full404 自动终审：`certificates/defense-paired-safe-transport-v1/full-cold-audit-final-acceptance-v1`
- full785 修复：`certificates/defense-four-batch-forcing-incremental-v1/full-union-repair-v1/run-local-r2`
- amax77 只读收割器：`certificates/defense-goal-runtime-v1/amax77-readonly-recovery-v1/live-run-v1`

full404 的等待终审器与主审脱离会话。它检测到 `audit.json` 后会自动重放 404 个源攻击、24/36/48 深度树、404×61 命中、809 项最小性信息和篡改负控，并在截止前写入终态验收。amax77 上的 novel/full forcing 与 four-incremental controller 由 PPID 1 的控制器维持，所有远端路径都位于 `/home/amax/xzq`。

## 当前数学边界

G7 仍未解决。paired 结构库已把 61 个候选压到 1 个结构 SAT survivor（shape 864）；这只表示它避开当前 1439 类结构，不能称为 LocalGame 安全。新增 404 类所参与的 UNSAT 行，要等 full404 终审成功后才能从条件结论升级。width11 的 finite exact-one endpoint-corner 独立块族已全部排除；下一候选是相邻半块耦合策略，它明确放弃独立块应答和 exact-one 端点归属。

## 安全边界

只允许 amax77；远端只在 `/home/amax/xzq`；nice 19；检测物理核及其 SMT sibling；MemAvailable 至少 128 GiB；工作盘至少保留 100 GiB；不执行删除操作。22:08 UTC 后不得继续授权范围内的研究计算。配额达到 4% 时只做封存，到 2% 时停止新的模型驱动探索，已脱离会话且带截止守卫的工作继续到终态或硬截止。
