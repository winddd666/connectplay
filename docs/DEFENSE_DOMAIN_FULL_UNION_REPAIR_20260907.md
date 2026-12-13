# Triple/four 全库闭包修复

这是对 common incremental runner 的 SAT 范围修复。旧 runner 的每轮分离只扫描 new518；triple 仅有有限已存 old267 条款，four 未扫描 old267。旧 UNSAT 在补入 sound 条款后仍有效；旧 SAT 不能称为全库闭包。

本修复对 triple 与 four 均使用有序联合库 **old267 + new518 = 785**，不是 new404。两个类型库的 catalog、manifest 与 source/tree cold audit 都由原 job 的 SHA 重新绑定。每个 fresh SAT model 从头扫描全部 785 类，发现命中后加负子句、重新求模型，直到 UNSAT 或全库无命中。SAT 仅表示这 785 类结构下的闭包，不能推出 LocalGame 安全，也不能解决全局 G7。

## 冻结输入与运行

- job：`certificates/defense-four-batch-forcing-incremental-v1/full-union-repair-v1/job.json.gz`。
- job SHA256：`23b15b6021b9d006fb6fb401418ae57be0d87a9f8356845dbf4474c5589ae568`。
- 本地已发现的历史 SAT 冻结为 123 例：triple 113、four 10。按旧分离轮数从少到多排列。这是冻结时本地已观察结果的子集，**不是全 frontier census**。
- 已验证的历史 new518 incidence clauses 可作为 warm start；逐条检查 target pool、目标个数和完整 incidence orbit，不能直接信任历史 SAT。
- 活跃运行：上述目录下 `run-local-r2`，只使用本机 CPU 4、nice 19、8 GiB AS；独立 SID 1048373，controller PID 1048374；不占用 CPU 5/6，不启动 amax77/78 新任务。
- 硬截止：2026-09-06 22:08 UTC。独立 guard PID 1048972 遍历整个受管理 SID（含嵌套 timeout 的不同 PGID），截止前 5 秒 TERM，截止时对仍存活、PID start token 相符的任务 KILL。
- `run-local-r2/acceptance-v2.json` SHA256：`a8bd94ca76a17c6a61048999c69a331f107fe5cd79a3efaa7a6ac7d54e31657e`。

## 验证和持久化

每例完成求解后，由另一个进程重新构造 solver、检查每条新增 incidence embedding、重放 UNSAT 或把完整 SAT assignment 加入 solver；终态 SAT 必须再次独立扫描全 785 类。验证通过后才写 `lifecycles/NNN.json`，仅有 proof 的结果不进入完成表。重建和审计复用已有 geometry/embedding 实现，独立性是冷重建和单独进程，不声称另写了一套几何算法。

实际执行源码在 `frozen-v2`；`frozen-source-binding-v2.json` 绑定全部 Python 源码及解释器。其 SHA256 为 `840c5f82fa608699c59e21920793f62aaa8c64f7b3fda9b6805e08ddf8bbda66`。运行中不得修改该目录。artifact certificates 通过 symlink 指向原仓库，读取依赖时有 SHA 绑定。

v2 写入采用完整内容 fsync、hardlink 原子发布、目录 fsync。`.partial-*` 文件保留；中断不能让不完整字节冒充最终 proof/audit/checkpoint。已发布 proof/audit 但还没写 lifecycle 的情况可在恢复时复核并接续。每例各有 600 秒 worker/audit 预算，超时保留 `unknown_worker_exit` 或 `audit_pending`，不得算作数学结论。

v1 运行目录全部保留。发现直接 exclusive write 的中断窗口后，未改其运行源码，冻结 v2 并受控重启；复制并复核已完成 6 例的 proof、audit、lifecycle，其余当前案例在新目录重做。v1 与 v2 对首例冷审结果 SHA 一致：`026fc50ab51a74be7cba4771f749391b2b6b1b13947cb80da9eff4d8be4536c7`。

截至 2026-09-06 16:54 UTC，已审完 10 例，均为 triple SAT；尚无新增 UNSAT。后续结果只从 `run-local-r2/lifecycles` 中带 proof/audit SHA 的完成记录统计。

## 恢复

先读取 `run-local-r2/acceptance-v2.json` 和 `frozen-source-binding-v2.json`，检查运行是否已存活，避免重复启动。继续计算要使用冻结源码 cwd/PYTHONPATH，保持 CPU 4/nice 19/8 GiB AS，并为新 SID 配置独立全 SID 截止 guard。已完成例可以继续使用；有最终 lifecycle 的 timeout/audit_pending 不会在同一 run 自动重试，要在新 run 只复制已审成功的 lifecycle/proof/audit 后重做。禁止覆盖或删除旧文件。

新加入的历史 SAT 或重试任务，应生成新的 job/运行目录，不改本次冻结 job。截止后需重新获得计算时间授权。

## 恢复与截止验收补充

`atomic-and-guard-validation-v1/acceptance.json` SHA256 `7d7dde53ba87071563f844d71a904a5a864423b92ffb9a8b369b8ad3c1b7778b`：验证 gzip 完整读取、写入冲突不能覆盖旧目标、模拟中断 partial 不会发布，以及实际启动的嵌套 timeout/不同 PGID 在 guard 截止后整个受管 SID 无存活进程。验收仅使用本机 CPU 4、nice 19 的短任务，所有测试字节保留。

16:55 UTC 的首个实质修复例：`incremental-triple-depth7-080-triple-depth6-020-parent-025`，历史 new518 的 6 条条款复用后，完整联合闭包又加入 **54 条 old267** 条款，经 23 轮取得新的 SAT，已独立冷审通过。这说明遗漏 old267 的风险在 triple 域实际发生；此例修复后仍 SAT，尚不是新增排除。

## 只读回收后的 supplemental 队列

从 amax77 `/home/amax/xzq` 的 r9/r10 及 recovery run 只读接收 161 组 completed lifecycle/proof；每一组先检验 lifecycle 结果哈希、proof JSON 完整性与 name/status 对应，远端未写入、未删除、未启动计算。staging 为 `supplemental-staging-20260906-1700-v1`，inventory SHA256 `8e259e14499f1e51fa08e4889e37d2e4fadd2d38f1d4e7d33fa9861a8175b687`。该回收包含 126 UNSAT、35 SAT（可能与原队列重叠，不得直接累加）。

剔除原 123 例后，新的 `supplemental-job-1700-v1.json.gz` 有 33 例（four 18、triple 15），与原 job 不相交；SHA256 `7960432d371e1924f71b5db60872365aea7ed5a6025b812eac489b55b55b7ab7`。优先 four ranks 4、7、8、9，随后其他四块与三块新收回 SAT。

CPU 0/2 最初短采样为 27%–34%，因此没有直接启动第二计算流。冻结的等待器 `launch-supplemental-when-idle-v2.py`（SHA256 `17ae685fdaaa2dc7d6a19d5d68ee99bb0aef60dc1781b9ad5ddd0d67e11c9745`）PID/SID 1053047，在 CPU 0、2、5 中仅选连续两次 5 秒采样均低于 10% 的核；CPU 3/4/6 禁用。满足条件后自动启动 `supplemental-run-local-r1` 的冻结 v2 求解与独立全 SID guard，仍 nice 19/AS 8 GiB、22:08 UTC 硬截止。若一直没有空闲核，则在截止前退出，不运行队列。精确进程和选择的 CPU 见启动后生成的 `supplemental-run-local-r1/acceptance-v1.json`；等待阶段见 `supplemental-wait-deployment-v2.json` 和 `supplemental-launch-wait-v2/preflight-*.json`。
