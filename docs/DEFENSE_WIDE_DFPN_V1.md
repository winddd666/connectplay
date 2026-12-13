DFPN 已实现为独立文件 `tools/local_game_wide_dfpn.cpp`，继续输出 `residual-hypergraph-potential64-v1`。原 basic C++、Python 独立核验器和旧批冻结包均未修改。`solve_strip_defense.py` 与 `run_strip_defense_batch.py` 新增显式 `--native-source`；每份结果同时记录实际源码和二进制 SHA-256，默认仍为原 basic 源码。

状态是包含最小化后的剩余目标族与准确空格数。偶数空格为 Maker 行棋、奇数为 Breaker；少于空格数的有效顶点留下一个合法中立落子。转移每次减少一个空格，所以状态图无环。哈希只用于表查询，命中仍比较完整状态。

证明数 0 表示 Breaker 已证可守，反证明数 0 表示 Maker 已证攻击。Maker 节点是 AND：证明数为子节点证明数之和，反证明数为最小值；Breaker 节点是 OR，使用对偶规则。DFPN 递归选择最小反证明数或证明数的孩子，以次小值和父阈值限制下一次展开。未证叶均从 `(1,1)` 开始；没有浮点或基于启发式产生的 0。

终端目标为空、Maker 已完成目标以及精确 dyadic 势函数是已证叶。另有两个直接战术事实：Maker 面前的单格目标下一步即完成；Breaker 面前至少两个不同单格目标无法一手全挡。Breaker 只有一个单格目标时仅搜索唯一必须阻挡的格，其他回复已有一手攻击证明。证明数求和采用饱和整数；饱和本身、状态预算、证书预算和内存失败全部返回 unknown。状态数统计的是首次进入表的状态，命中缓存不消耗新状态额度。

搜索可合并具有完全相同目标关联的顶点；输出证书重新展开对方所有合法格，包括这些相同关联的格及合法中立落子。独立 Python 核验器使用普通整数和集合重新构造剩余目标、全量对方走法、空格奇偶和精确势函数；不调用 native 搜索或 twin pruning。先保存压缩原始 native 输出，再核验完整证明。缺失、多余、错误方、错误目标、非法选择或不可达证书行均拒绝。

最后静态版通过 18 项测试，共 12.28 秒。它与重新编译的 UBSan 版本分别对全部 32,768 个四格目标族作旧 labelled `LocalGame` 差分，并逐一独立重放完整证明，合计 65,536 次证明。另有 192 个随机六/八格目标族、128 个三格剩余族的合法奇偶检查、64 位最高位及全宽边界、势函数严格阈值相等、错误 side/targets/choices 与漏掉中立回复等测试。测试限定本机 CPU 0、1，总时限 119 秒，使用新显式 `pytest-basetemp-run02`；未清理旧目录。

同一台本机、2 百万新状态、每调用 12 秒的有限对照如下。两算法所有已决输出均有独立完整证明重放；这些运行时间只描述此对照环境。

| upper 条带 | basic | DFPN | 已决证明重放状态 |
| --- | --- | --- | --- |
| 4×7 | unsafe；994 状态，0.0075 秒 | unsafe；16,772 状态，0.0561 秒 | basic 965；DFPN 1,048 |
| 4×8 | unsafe；1,857,401 状态，9.0006 秒 | unsafe；527,136 状态，2.0109 秒 | basic 1,991；DFPN 1,927 |
| 4×9 | unknown；2,000,001 状态，10.2651 秒 | unknown；2,000,001 状态，10.2085 秒 | 无证明，无排除结论 |

8 列这一题减少 71.6% 新状态、耗时约缩为 1/4.5；7 列更慢，9 列尚无改善证据。没有据此声称所有长条带都会提速。第一版缺少立即威胁处理，性能较差；旧程序与诊断输出仍保留。

正式对照冻结后仅运行 4×8 upper 已知完整对照，以及按 9、10、14、15、16 排序的五个 upper 家族。每题最多 50,000,000 新状态和 1,800 秒 native 时间；最多四个空闲 CPU，nice 19，每进程 64 GiB 地址空间。root 通用 guardian 覆盖启动、子孙进程、证明保存和重放，整批最多 7,200 秒；64 GiB MemAvailable 与 8 GiB 磁盘底线及用户绝对截止仍生效。固定家族的 unsafe 只排除这个铺法和目标分配；所有 unknown 保持未决。

源码 SHA-256 为 `e9bd2ec378a241d914deff0868960a641aaffd262bfded16d072282b71afd83e`，静态二进制 SHA-256 为 `3f03858048414a74acf82566d1f1c78b3521ef55a816fbc07b0589872caed7f3`。编译为本机 `g++ -static -O2 -std=c++20 -Wall -Wextra -Werror`；未依赖 amax77 的旧编译器。

正式批于北京时间 2026-09-06 **03:01:32** 启动，目录 `/home/amax/xzq/connectplay-strip64-dfpn-v1-20260906`，launcher PID **4165975**，受护 session / PID **4165976**，start_ticks **133252864**。启动前确认 basic session 4144949 已正常退出，`successful=true, remaining_members=0`，并扫描 /proc 确认没有其存活成员；CPU 24–31 全部实测空闲，launcher 再次选出 **[24,25,26,27]**。预检内存余量 1,019,360,403,456 字节、磁盘余量 308,531,961,856 字节，无 GPU。guardian 开始结束时间为北京时间 **05:01:22.172047**，硬截止 **05:01:32.172047**，比用户绝对截止更早。

冻结压缩包 `certificates/defense-wide-dfpn-v1/deployment-source.tar.gz` 为 1,060,357 字节，SHA-256 **`785c2238f58d2b7cb3a5cacbc95981d8820dfcbf835b375f46c3094c78e62d1b`**；52 份 payload 在远端逐文件核验大小和哈希，加清单共 53 文件。输入 matrix SHA-256 **`9e13bea92c6332d60f10eed6051d3e1228a2038dfd3816a637cf7a09849b5a60`**，launch-config SHA-256 **`b821e0e7968fd3ab252cfbc094d40ab43e5b0bcb1a2e6bcf0d4259dfabb1c4df`**，source-manifest SHA-256 **`1c875a200c0ea4ab544f34dfdf0e8b14a761aaf6a7723ce5bfc27197c7be7fb7`**。完整安装记录为本目录 `deployment.json`；远端日志为 `logs/launcher.*`、`logs/worker.*`、`guard-events.jsonl` 和各 case 的 stdout / stderr。

北京时间 03:03:04 启动后复核：全部冻结源文件哈希仍匹配；九个运行中的 batch / wrapper / native 进程均在正确工作目录，继承 CPU [24,25,26,27]、nice 19 和 64 GiB 地址空间限制；全部 stderr 为空。n8 对照完整 unsafe，527,136 搜索状态、0.866 秒、1,927 独立重放状态。n9 已得到完整 unsafe，5,556,619 搜索状态、11.728 秒、5,889 独立重放状态（重放 0.606 秒）。同机先前 basic n9 用 25,986,045 状态、65.19 秒：此题 DFPN 新状态减少约 78.6%，耗时约为 1/5.6。两次 CPU 和运行时条件并非完全一致，状态数比时间更能直接说明搜索变化。n10、14、15、16 此时仍未产生最终证据；快照为 `postlaunch-audit.json`。源码冻结后未改动正在运行的程序。

北京时间 03:05:58 的第一份归档保存在 `certificates/defense-wide-dfpn-v1/completed-20260905T190558Z/`。19 份文件按远端大小与哈希下载核对；n8 和 n9 完整证书再次在本机 CPU 0、1 上独立重放，分别为 1,927 和 5,889 状态。n9 `result.json` SHA-256 为 `e9f8e12e6701f75e7acbc617ea6243a9141252f85440a963d97705419c12b89d`，压缩 native 完整证明 SHA-256 为 `b742f0ab77fec186205a044ed5d8788f3a36af9e20c1a87330c8ead42c467e80`。n10 在 50,000,001 次预算检查处停止，185.829 秒，状态为 `unknown_state_limit`，没有完整证明或排除结论；归档保留了其原始 native 输出。
