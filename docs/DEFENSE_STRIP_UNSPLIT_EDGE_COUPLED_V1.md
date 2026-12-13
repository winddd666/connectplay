# 四行条带的未拆分边耦合候选，版本 1

## 结论与当前边界

下一类值得做一次完整精确博弈的防守是 **width 11 相邻双块的未拆分边耦合**
（下文简称 ECP11）。它把两个相邻的 `11×4` 半块合成一个 `22×4`、88 格的响应
单元；内部边界的两条对角 `2+2` 交段不再交给某个端点，而是各保留为一个跨半块
的四元目标。响应者可以在同一 88 格单元的另一半落子。

这不是 G7 防守结果。当前已经核验的是目标几何、物理覆盖、闭包范围和若干有界
负控；88 格局部博弈仍为 `unknown`。选择这类的严格理由是它同时违反 width 11
全有限角周期闭包的两个必要假设：原 `11×4` 块不再独立应答，内部边界也不再是
`exact-one-endpoint`。因此已有闭包定理不能排除它，而安全证书一旦找到又能直接
提升为周期 `(22,4)` 的全局 G7 防守。

实现、检查器和本轮新证据均为新文件；既有证据没有改写或删除：

- `src/connectplay/strip_edge_coupled.py`，SHA-256
  `cc01cc54c8d9547fa65f58706c301e45e53358fc6e06262002b6d425111304e2`；
- `tools/screen_strip_edge_coupled_pair.py`，SHA-256
  `bbb04153063f5433994027d519c99231cfc7a66233bd46cc0ecc6efb50a51d7d`；
- `tests/test_strip_edge_coupled.py`，SHA-256
  `44e376a24f5ee037823c2f5c5567de08cb5c2c5d3d5052daee20bcad0255b8b2`；
- `certificates/defense-strip-edge-coupled-v1/width11-forcing-screen-v2.json`，
  SHA-256
  `7128dbe4a9ca258621f8377c65ef2e77b1e71f7aa1a5e1bd522b29fee778f5fa`；
- `certificates/defense-strip-edge-coupled-v1/width11-paired1439-containment-screen-v1.json`，
  SHA-256
  `632e175f39c8443a2a3814966b2a9911a44d13c24bc1c7bfddc0a52aa6f2e9ec`。
- `certificates/defense-strip-edge-coupled-v1/width11-paired1447-containment-screen-v1.json`，
  SHA-256
  `c8e160efe3c56f88c03b393610accc778f443f2a2b4d76dc1643593ac492b79f`；
- `certificates/defense-strip-edge-coupled-v1/pairing128-acceptance-v2.json`，
  SHA-256
  `1622f9283c15aeef288b0f0f626aca7f482769df84f00e2561b3cfdbf4834ea1`；
- `certificates/defense-strip-edge-coupled-v1/width11-pairing128-prototype-audit-v2.json`，
  SHA-256
  `742b5178d470905455eaac20822c77ef664098dacdc42e1b5458305958d89e2e`。

## 对 width 11 全有限角周期闭包的独立复核

闭包记录
`certificates/defense-strip-corner-pairing-v1/width11-all-finite-corner-periods-closure-v1.json`
的 SHA-256 是
`8b6a8a58e15e8322794c80df6acdd73c06370521947fd38b77ee723b006dd963`。
以下四点可以从记录和源证书独立重建。

1. 周期为 `p` 时有 `p` 条水平块边界，每条边界有两种对角斜率。若每个交段必须
   由恰好一个端点块取得二元角目标，角 incidence 总数恰为 `2p`。它们落在 `p`
   个块上，所以至少一个块有两个角目标。这里没有假设周期是 1 或 2。
2. 四角的六个无序二元子集在矩形反射群下恰分三轨：horizontal 为
   `{UL,UR}/{LL,LR}`，vertical 为 `{UL,LL}/{UR,LR}`，diagonal 为
   `{UL,LR}/{UR,LL}`。接受的三个代表分别绑定到
   `5457994271c1ecf36d5dc6f2ac149fd406e0eb1133290c5fced717e0d81e550c`、
   `00a6a9bb667a4ce3686fe09d935f83439d1e16b440f142da583e7a5462e5c5f4`、
   `22ca6ccb362f3e0ea6bc286396f18410d08f700e4cbc58e56118ce02a4879e7c`；三者都有
   width 11 的 `unsafe` 重放。
3. 从角集 `P` 增加到 `C⊇P` 后，最小目标规范化可能删除旧目标，但每个被删除的
   旧目标都包含某个新保留目标。旧攻击完成原目标时也完成这个子目标，故攻击对加角
   单调。审计的 `monotone_dominance_checked` 正是逐目标检查这一包含关系，方向正确，
   不能反向用来攻击目标更少或目标被四元交段替换的族。
4. `p=1,2` 的枚举分别得到 2、5 个反射/平移类，SHA-256
   `8aecdaacf33b2a9f8041ecf349495a20efe3099a819cda0818565d764eb80979`。
   这只是一项有限枚举控制；任意有限 `p` 的结论来自前述 `2p` 计数、三轨证书和
   单调性。

因此闭包声称的精确范围成立：统一的 width 11、`11×4` 划分；每个 `2+2` 交段
恰交给一个端点；每个块只在自身 44 格内响应。它没有覆盖跨块耦合响应、未拆分交段、
不同目标族或全局自适应策略。ECP11 不是给旧定理找一个更长角周期，而是移除了其
`2p` incidence 的前提，并把两个半块的博弈合为一局。

## ECP11 的精确定义

令响应单元

```text
C(i,j) = {22i,...,22i+21} × {4j,...,4j+3}.
```

不同 `C(i,j)` 不相交。以下坐标均相对 `C(0,0)`：左半块为 `x=0..10`，右半块为
`x=11..21`。每一半先取现有 width 11 构造中不含角的固定目标。再加入左半块外侧
角 `UL={(1,0),(0,1)}` 和右半块外侧角
`UR={(20,0),(21,1)}`。内部边界加入两个未拆分目标

```text
X+ = {(9,0),(10,1),(11,2),(12,3)}
X- = {(12,0),(11,1),(10,2),(9,3)}.
```

包含极小化后共有 106 个目标，长度分布为
`2:2, 3:8, 4:72, 7:24`。目标掩码的规范 JSON SHA-256 是
`3e36381a3d5e97aa72466c40b0de1c9b998a184b59b0fd0d1880922a57c82f89`。
按 `(22,4)` 取模枚举 88 个起点和四个方向，352 条物理 G7 全部包含至少一个平移
目标；证据中为 `covered=checked=352`。

局部状态可以朴素写成 88 位 Maker/Defender 占用掩码 `(M,D)`，轮次从
`88-|M|-|D|` 的奇偶恢复。更适合精确搜索的规范状态是

```text
(empty_count, inclusion-minimal residual edge masks).
```

Maker 落子把该点从每条活边删去；Defender 落子删除包含该点的活边；每步重新做
包含极小化、稠密重编号，并在活跃点少于 `empty_count` 时保留一个中立落子等价类。
根的 `empty_count=88`，偶数状态轮到 Maker，奇数状态轮到 Defender。跨半块耦合只
发生在同一 `C(i,j)` 内；响应不能跨越 22 格响应单元边界。

若 88 格局部局有 Defender 完整证书，每次全局 Maker 落在唯一的 `C(i,j)`，就调用
该单元的局部策略，并把应手也落在同一单元。局部交互始终按 Maker/Defender 成对
推进；88 为偶数，合法性与普通独立块提升相同。物理覆盖又保证每条全局 G7 包含
一个受保护目标，所以这份局部安全证书会直接证明周期 `(22,4)` 的 G7 防守。

## 为什么已有负证据没有封闭它

- width 11 的 horizontal、vertical、diagonal 两角攻击都要求同一个独立 44 格局部
  博弈含某个两角子族。ECP11 每个半块只有一个二元角；另两条内部交段是跨半块四元
  目标，而且应手可来自另一半。旧攻击不能按闭包证明原样复用。
- 对 829 个已经接受的短强迫类型做了同一注入下的目标包含搜索，106 目标中没有直接
  命中；用时 108.338 秒，来源 screen SHA-256 为
  `c211cc7f34ff2d0849e85ab3e0b429e59169fc9945436a1e06fcadf822d2d782`。
  三个较浅的本地 recognizer（centered fork、forced reply depth 2/3）也都是 0。
  这些未命中只排除直接包含运输，不排除更长或组合攻击。
- paired raw/exact24 证据依赖源目标族与攻击之间的 incidence 同构；不能只凭目标数
  把攻击搬到这个 88 格族。cycle 9 已回灌到 full1439，冷审后 shape 864 仍为新的
  structural SAT；随后 cycle 10--17 又产生八类，cycle 17 消灭了该 survivor。最终
  full1447 library SHA-256 为
  `e0c2246c33c33642bf04e28d3fba298c4ce3e1517cea51d29998a6933b0a9ba7`，37 个 exact
  类型对 61 个 structural 候选给出 `0 SAT / 61 UNSAT`；sealed manifest SHA-256 为
  `84107e195a17b1c9c0c2b97edfd0fd6e5ac3f61e98b5ef98b64e322761a195f2`。ECP11 先继承
  full1438 的 1,438 次 miss，再逐一重筛 cycle 9--17 九类；合计 1,447/1,447 均无
  direct containment，新增 cycle 10--17 为 0/8 命中。该记录绑定 final1447 library、
  旧 1,438 类型集和 `find_containment` 实现；`independent_solver_audit=false`，所以它只
  排除直接包含运输，不能推出 ECP11 安全。paired 路线当前没有产生可直接运输到 ECP11
  的攻击证书。
- 指数 12 平移格 no-go 枚举的是每个 12 格基本域自行应答的局部能力。ECP11 的基本
  响应域为 88 格，并显式含两个跨原半块目标，因此不在该定理的面积、目标和响应范围内。
- 旧固定几何 `11/12` 上界没有包含这种跨原块动态响应；`width 12..16` diagonal 的
  unknown 也不能作为正负证据。

## 已完成的本机有界控制

新检查器先验证覆盖和结构，再可调用已验收的 64 位紧凑 pairing-DFPN。后端 SHA-256
为 `2767ee091a7cfbe91aa7060ddd30d93a7390041c4493f6fb8de45db25ba6be82`。
缩小同一构造得到以下控制；每个 `unsafe` 的残余攻击均由 Python 集合语义重放，
但这些是 producer 后立即重放的开发控制，不冒充另一份冷审。

| 半宽 | 面积 | 结果 | native visited | 重放状态 | 记录 SHA-256 |
| ---: | ---: | --- | ---: | ---: | --- |
| 4 | 32 | `unsafe` | 464,295 | 1,313 | `1893861edfaa83e24338994fd6a20cf52b9cc320e0d92d0acac4bcc3503b339d` |
| 5 | 40 | `unsafe` | 52,964 | 811 | `d273c2665d8b04afbc6a6d4b5cbb9039f906bc3bd1f77e31ce050203c7001823` |
| 6 | 48 | `unsafe` | 81,607 | 5,993 | `c7e9b7209913244133b48eb6480219900f6d6ae16cd64218a2b854bb1acaa8fe` |
| 7 | 56 | `unsafe` | 696,047 | 8,200 | `33f1ac4eb76c8df7d7d45f80fcd30db94f6354d3b850e90cf0cf657eeab125e5` |
| 8 | 64 | `unknown_time_limit` | — | — | `7ebdab2fbc89636ccc3df76164f7a09a57ba20d802c41be8163c4e2a54eb6d79` |

width 8 的 45 秒超时没有数学结论。width 4–7 的负结果说明“未拆分”本身不是防守
定理，也提供下一后端的回归负控；它们不能按宽度单调搬到 width 11。

## 最小可证伪、可证成实验

实验只需要求解上述唯一的 88 格、106 目标局面，不枚举更多角周期或相位。水平反射
得到等价相位，无需另跑。建议实现
`residual-hypergraph-pairing128-v1`：目标和占用使用两个 64 位 word；状态键仍为
`(empty_count, normalized minimal residual edges)`；搜索递推、一个中立落子类、势函数叶
和不相交 pairing 叶保持现有语义。利用只有 `X+、X-` 两条边跨半块的事实，在状态哈希和
分支排序中记录左右残差与两条 separator 边；这只是性能表示，不能把左右游戏独立求解。

后端已经通过以下验收门：

1. 新后端在当前 2,304 个 `size<=64` 差分语料、width 4–7 负控上与冻结后端结果一致；
2. 新 Python-int 重放器支持 `size<=128`，从集合重建全部 residual 后继，枚举对手的
   每个活点与一个中立类，独立验证势函数/pairing 叶；
3. 对错误 board size、轮次、漏应手、不可达 choice、重叠 pairing、越界目标、十进制
   溢出和修改一位目标掩码做拒绝测试；证书根同时要求原始有序 target mask 完全相等及
   `raw_targets_sha256` 相等，不能再由稠密规范化吞掉物理 bit 变更；
4. 运行记录绑定源码、二进制、106 目标 SHA、覆盖记录、参数、终态和证明哈希。

acceptance v2 共跑八种 `(pairing_nodes,order_seed)` 组合，每种 288 例；旧 64 位静态后端、
新 128 位静态后端和 UBSan 后端 2,304/2,304 语义一致，2,304 份终态证书均由 Python-int
重放，九项篡改负控全部拒绝。原型随后用 `max_states=10,000,000`、300 秒、4 GiB
address-space、`pairing_nodes=32, seed=8` 搜索；在 182.323 秒、5,574,720 个状态后得到
`unknown_memory_limit`。独立 audit v2 核验目标、覆盖、二进制、acceptance 和 unknown
边界；没有 proof，不能据此判断 ECP11。原型启动时曾短暂为 NI=0/CPU0--7，约 90 秒时
就地修正为 NI=19/CPU3；调度偏差已由独立记录披露，因此该原型只用于规模估算。

正式冻结实验为四个顺序种子 `0,1,8,2^64-1`，每路一个物理核、NI=19、192 GiB
address-space、`max_states=1,000,000,000`，总 address-space 上限 768 GiB。启动前双重
3 秒采样同时检查控制核 `0,6`、lane 物理核 `2,3,4,15` 和全部 SMT 兄弟
`32,38,34,35,36,47`；初始
`MemAvailable>=896 GiB`，运行中连续两次低于 128 GiB 即收口，磁盘下限 100 GiB。
独立 PPID1 guardian 让每条 lane 先按 PID、start_ticks、cwd、uid、exact binary/cmdline
自注册再 exec 求解器；它在 controller 心跳失效后仍持续执行内存、磁盘和 SMT 守卫，
22:07:55Z 开始截止收口，并在 22:08:00Z 前最终 SIGKILL 精确匹配的 lane。controller
每轮反查 guardian 的 PID/start_ticks/cmdline/exe/cwd；guardian 失活即停全部 lane。

正式使用的本地冻结包为 `certificates/defense-strip-edge-coupled-v1/deployment-amax77-r6/`，
manifest SHA-256
`7c8db8efb8fcbaadb5a80e2458cfcdcc87d0a546c45d558d5ec51ddf22e3ee79`；递归精确树审计
SHA-256 `a0f58f46356be930aabd3f37101872e12e81150a3fd2fd659cf6a873b9aec00e`。
较早冻结均保留且绝不复制或复用：r1 因审查生成了未入清单的 `__pycache__`；r2 的
controller CPU1 被现有任务占满；r3 的 lane7 SMT 兄弟 CPU39 被现有任务占满；r4 使用
了未采用的 20/52 备选对；r5 改为 controller 6/38 和 lane15/47，但错误调用远端
`/usr/bin/python3`（实际为 Python 3.8），guardian 在导入 `datetime.UTC` 时退出，readiness
门禁拒绝继续，**0 条 lane 启动**。失败的 remote deployment-r1/run-r1 均原样保留。

r6 使用全新 remote deployment-r2/run-r2，并把 launcher、controller、guardian、lane gate
全部绑定到 Python 3.12.13 的绝对路径和 SHA-256
`d778d0b551287fb5f06c4464f78b616c086f8d42e94d8cfc209b12324cf937a1`，同时设置
`PYTHONDONTWRITEBYTECODE=1`。2026-09-06T19:08:07Z 远端 preflight 再次双采样六组核，最大
busy fraction 为 0.003390；四条 lane 随后启动。controller PID 2607544、guardian PID
2607551 均为 PPID1、NI=19，分别固定 CPU6、CPU0；lane PID 2607557--2607560 分别固定
CPU2/3/4/15，登记 start_ticks 与 `/proc` 一致，每路 soft/hard RLIMIT_AS 均为
206,158,430,208 字节。启动后 SMT 最大 busy fraction 为 0.003322，MemAvailable
1,055,310,086,144 字节，磁盘余量 282,252,103,680 字节。正式部署回执 SHA-256 为
`f02c9b0f8492ca0f4b9074934d601218dfa7bad2217cb7b40e775fc477ae93b8`。
19:12:38--19:12:58Z 的只读 `/proc` 双点观察显示四 lane 各增加 0.69--0.91 GiB RSS，
每条恰消耗约 20 秒 CPU；按 VmSize 斜率线性外推，会在 20:25--20:48Z 触及 192 GiB
address-space cap，早于硬截止。但分配率和搜索率可变化，也可能先出现数学终态，所以这不是
保证。观察记录 SHA-256 为
`fec1e7a7f1f17dbc7e3ca728e931b227ec4b60680bc718ffd201405310638ae1`。本机已经另设只读
systemd sampler，只按四个固定 PID/start_ticks 读取 `/proc` 和 exact r2 输出元数据，每 120 秒
写不可变快照并在 22:15Z 封存；它不发送信号，不启动新 lane，远端零写入。六项
PID/start_ticks/CPU/cwd/cmdline/root 篡改负控和一次 live dry-run 均通过；acceptance SHA-256 为
`f2f58a345e86a0fb326f04bb252686eaec9d244f96e11ab4c6bd932655a65d86`，部署记录 SHA-256 为
`82c59ee1eb9280959ebc095d27e069753c55780f1b064f40af8dd55bd0213614`。19:17:59Z 的 dry-run
仍见四 lane 身份完全匹配、每条约 22.4--22.8 GB RSS；这只是资源/CPU 部分进度证据。

本机 systemd user watcher v3 独立监视新的 remote r2 两路径，旧 watcher v2 和更早 watcher
及其白名单均未改。它仅以只读 SSH 访问两个精确 ECP 路径，使用 `O_NOFOLLOW` 和 fd
`fstat` 绑定 device/inode/size/mtime，限制 64 项、单结构文件 256 MiB、每轮 384 MiB，并在
22:15Z 封存 manifest。acceptance v3 SHA-256 为
`799644a6f9282f28a84e99771538639552a990ddd6c466d3784009173466aa43`；部署记录 SHA-256 为
`45a45f20a652d770bce788997f12a829855a6e260d2a89384d2e34ba0b8c81d5`。服务从启动即
NI=19、CPU3；超过 256 MiB 的单个 terminal native 输出不会自动回传，仍保留在远端。

`safe` 的可接受证书是一张 Defender residual DAG：根绑定 88 格和 106 个目标；Maker
节点完整枚举所有活点和一个中立类；Defender 节点给出一个合法应手；每个叶由空目标族、
精确势函数或显式不相交 pairing 结束。独立 Python-int 重放后再与 352/352 覆盖记录组合。
这将证成 ECP11，并按上面的单元提升证明 G7 防守。

`unsafe` 的可接受证书是一张 Maker residual DAG：Maker 节点给出一个合法着法；每个
Defender 节点枚举所有活点和一个中立类；每条分支最终出现空 residual edge。独立重放后，
它严格证伪这一个 106 目标族及其反射相位。随后应贪心删除目标并逐删给出 Defender 证书，
形成包含极小攻击核，同时报告核是否使用 `X+` 或 `X-`。这不会排除其它跨块耦合目标族。

## 本地复现

```bash
PYTHONPATH=src .venv/bin/python -m tools.screen_strip_edge_coupled_pair \
  /tmp/ecp11.json --width 11 --screen-short-forcing

PYTHONPATH=src .venv/bin/python -m tools.screen_strip_edge_coupled_pair \
  /tmp/ecp7.json --width 7 \
  --native certificates/defense-pairing-dfpn-compact-v1/build-v2b-bytes/pairing-dfpn-compact-bytes-static \
  --max-states 10000000 --seconds 45 --pairing-nodes 32 --order-seed 8

PYTHONPATH=src .venv/bin/pytest -q \
  tests/test_strip_edge_coupled.py tests/test_strip_periodic.py
```

当前远端四条 ECP11 lane 正在受守卫运行。原型和任何未来的资源停止仍为 unknown；没有把
它们提升为数学结论。
