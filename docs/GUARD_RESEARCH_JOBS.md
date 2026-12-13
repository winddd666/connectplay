# 本轮研究进程守护

`tools/guard_research_jobs.py` 为登记的独立 session 提供截止时间、内存和磁盘保护。真实脚本的最终期限固定为 **2026-09-06 01:00 UTC，即北京时间 09:00**；本轮配置在 **00:59 UTC / 北京时间 08:59** 开始 SIGTERM，10 秒后仍存活则 SIGKILL。运行日志追加写入，不删除任何文件。

注册示例，必须在授权的 xzq 研究工作目录中执行，并使用刚核实的 PID 和 `/proc/PID/stat` 启动时间：

```sh
python guard_research_jobs.py register \
  --config guard-v1.json --log guard-v1.jsonl \
  --xzq-root /home/amax/xzq \
  --allowed-root /home/amax/xzq/THIS_RESEARCH_DIRECTORY \
  --job NAME:PID:EXPECTED_START_TICKS \
  --poll-seconds 5 --grace-seconds 10 \
  --memory-floor-gib 64 --disk-floor-gib 8
python guard_research_jobs.py run --config guard-v1.json
```

由部署者将 `run` 放入独立后台 session，并把启动器输出追加到研究目录的日志。配置文件必须是新文件。每个 job 的根进程必须同时是 session 和 process group 的 leader；守护记录 UID、PID、启动时间、SID、PGID、cwd，并给实际成员打开独立 pidfd。发信号前再次核验身份和授权 cwd，信号只通过 pidfd 发送，不使用按数字 PID 或进程组发送信号的回退。

Python 缺少 pidfd 接口时，只允许已核实的 Linux x86_64 syscall 回退：pidfd_open 434、pidfd_send_signal 424。启动时先对自身执行打开和 signal 0 能力检查；无法使用 pidfd 则安全退出。已退出成员的 fd 每轮关闭，历史身份保留在追加日志中。

守护继续发现登记 SID 中的同 UID、授权 cwd 成员，因此 leader 正常退出后仍可处理其孤儿子进程。另起独立 session 的新队列应显式登记；守护运行期间可以在配置的 `jobs` 列表追加合法记录，其他配置字段保持冻结。所有队列结束时守护退出，之后的新队列需要新守护。

MemAvailable 低于 64 GiB，或 xzq 所在盘的可用空间低于 8 GiB 时，当前登记任务以 `resource_stop` 原因结束。日志明确这不是数学不可守结论。守护及同 UID 的登记成员设置 nice 19；成员优先级调整使用身份前后核验的 `setpriority`。不调整他人任务、系统服务、cgroup 或 GPU 设置。

本地模拟验证了错误启动时间不影响进程、deadline 处理孤儿、退出 fd 释放、内存/磁盘触发时无关 session 保持存活，以及 ctypes pidfd 回退。测试只使用自行创建的短进程；模拟测试单独修改其时钟上限，不改变真实截止日期。
