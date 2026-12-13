# ECP11：固定配对与准备手的限制

2026-09-06，作为 V9-r2 之后的新增研究记录。既有主结果、恢复文档和 V9-r2 均未改写。

ECP11 仍未证明可守或不可守。以下结论只针对 `22×4`、88 格、106 目标的这个局部游戏。

## 固定配对不成立

左半块 52 个目标已经强制以下五对（格号采用 22 格一行）：

`{1,22} → {45,68} → {23,67} → {2,44} → {0,3}`。

这些选择使尚未覆盖的目标 `{0,22,44,66}` 仅余 `66` 一个未配对点，产生矛盾。
每一步都核验了实际目标身份、先前配对不能覆盖该目标，以及剩余两个点的唯一性。
因此整个 106 目标族也不存在不相交的固定配对防守。两个内部四元交段的
`6×6=36` 种代表配对选择不能修复这一矛盾；动态应手仍在结论范围之外。

证据：`certificates/defense-strip-edge-coupled-v1/static-pairing-separator-v1/`。
其中 `result-v1.json`、`acceptance-v1.json` 和 `NOTE.md` 记录了证明、四项篡改负测、
四格结构分隔集，以及尚未证成的动态分解。左半局的单独小预算求解仍为 UNKNOWN。

## 连续立即威胁无法突破

“立即威胁”指 Maker 本手未直接获胜，但留下一个只差一格的未阻断目标。
若只留下一个这样的格，Defender 必须占它，否则 Maker 下一手直接获胜；若留下
两个不同的格，就形成双重威胁。

从空盘枚举所有连续立即威胁及唯一挡点，完整 DAG 只有 25 个状态、40 条转移、
9 个链终止状态，最多四对强迫手，没有双重威胁。独立集合检查器重新枚举合法格，
验证所有转移和根目标身份；四项篡改负测及另一代理的只读重放均通过。

证据：`certificates/defense-strip-edge-coupled-v1/immediate-threat-closure-v1/`。

## 一次准备手也不足以强制获胜

这里的准备手（quiet move）严格定义为：Maker 的合法落子既没有直接获胜，
也没有留下立即威胁。这个定义不判断着法质量。

把攻击策略限制为：在每条分支上至多使用一次准备手，其余均为立即威胁，仍可
构造 Defender 的反驳策略。搜索访问 81,731 个状态；根反驳证书包含 14,650 个状态、
33,336 条转移，其中 2,040 条消耗准备手预算，证书内最长分支含 14 个 Maker 回合。

独立集合重放逐点验证每个预算内 Maker 动作都有一个合法 Defender 回应；立即威胁
的唯一挡点、准备手计数递减、物理目标绑定、后继身份与整个 DAG 闭合均通过。
四项篡改负测和另一代理的独立只读审查也通过。

因此，如果无限制 Maker 必胜策略存在，沿证书提供的 Defender 选择，至少有一条
分支必须使用两个准备手。这不排除两次以上准备手的攻击，也不证明完整局部安全。

证据：`certificates/defense-strip-edge-coupled-v1/one-quiet-refutation-v1/`。
证明 SHA-256：`8b426f9ad3cdf4162a2e459d2896769b6afbef2d6465d6f81064e00046458f96`；
独立审查 SHA-256：`f8213714e205f52e4e0de91b62bf26eb608804e1cafb683e739cfff68511131a`。

可重复核验：

```sh
PYTHONDONTWRITEBYTECODE=1 nice -n 19 taskset -c 3 .venv/bin/python \
  tools/audit_ecp11_immediate_threat_closure.py \
  certificates/defense-strip-edge-coupled-v1/immediate-threat-closure-v1 --verify-only
PYTHONDONTWRITEBYTECODE=1 nice -n 19 taskset -c 3 .venv/bin/python \
  tools/audit_ecp11_one_quiet.py \
  certificates/defense-strip-edge-coupled-v1/one-quiet-refutation-v1 --verify-only
```

## 下一步与恢复边界

继续等待现有四路完整搜索；之后值得比较按准备手预算递增的攻击搜索，以及保留
动态应手的分隔集组合。现有结果尚未给出完整组合规则，不应直接把两个半局当作
互相独立的游戏。

本轮另补了两个实际运行的 v4 增量控制目录的只读采集：
`connectplay-four-v4-controller-metadata-v1.service`，每 180 秒保存元数据到
`certificates/defense-goal-runtime-v1/four-v4-readonly-recovery-v1/live-v1/`。
它固定监视 amax77 上 `/home/amax/xzq` 下的 r9/r10 两个 v4 控制目录，零远端写入，
22:15 UTC 前封存；原 watcher 继续运行。首次采集十项，哈希一致、无读取错误。

ECP11 的现有求解器只在终态输出结果，搜索表没有可续算的磁盘检查点。
Codex 额度耗尽不会终止脱离会话运行的进程；服务器故障或截止中断则可能损失
内存中的搜索表。只读 sampler 保存 CPU/内存/输出进展，不能替代搜索检查点。
计算授权仍于 2026-09-06 22:08 UTC 截止，128 GiB 可用内存与 100 GiB 磁盘下限不变。
